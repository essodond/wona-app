"""Cycle des paiements d'une course.

1. Après acceptation, le vendeur paie prix + frais (``initier_paiement``).
2. La confirmation est toujours relue auprès du prestataire
   (``synchroniser_transaction``) : ni le mobile ni une notification ne
   suffisent.
3. Après livraison, Wona garde sa commission et verse le solde au livreur
   (``declencher_versement``) ; après une annulation, le prix est remboursé
   au vendeur (``declencher_remboursement``).

Les appels au prestataire ont lieu hors des transactions de base de données
pour ne pas garder de verrou pendant une requête réseau.
"""

import logging
import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import APIException, PermissionDenied

from core.utils import notifier
from courses.models import Course, Paiement

from .models import EcritureComptable, TransactionPaiement
from .prestataires import ResultatPrestataire, obtenir_prestataire


logger = logging.getLogger(__name__)

STATUTS_ANNULES = {"annulee_vendeur", "annulee_livreur"}
INDISPONIBLE = "indisponible"
INCONNUE = "inconnue"
DELAI_OPERATION_INCONNUE = timedelta(minutes=15)


class Conflit(APIException):
    status_code = 409
    default_detail = "Cette opération de paiement est en conflit avec une autre."
    default_code = "conflit_paiement"


def montants_course(course, prestataire=None):
    prestataire = prestataire or obtenir_prestataire()
    prix = int(course.prix_livraison)
    commission = int(course.commission_wona)
    frais = prestataire.calculer_frais(prix)
    return {
        "prix": prix,
        "frais": frais,
        "total_a_payer": prix + frais,
        "commission_wona": commission,
        "net_livreur": prix - commission,
    }


def solde_fonds_course(course):
    """Montant encore détenu pour la course (crédits − débits)."""

    totaux = {
        ligne["sens"]: ligne["total"]
        for ligne in EcritureComptable.objects.filter(
            course=course, compte="fonds_courses"
        )
        .values("sens")
        .annotate(total=Sum("montant"))
    }
    return totaux.get("credit", 0) - totaux.get("debit", 0)


def _ecrire(transaction_paiement, lignes):
    """Enregistre des écritures équilibrées (débits = crédits)."""

    debits = sum(m for _, sens, m, _ in lignes if sens == "debit")
    credits = sum(m for _, sens, m, _ in lignes if sens == "credit")
    if debits != credits:
        raise ValueError("Écritures déséquilibrées.")
    for compte, sens, montant, libelle in lignes:
        if montant:
            EcritureComptable.objects.create(
                transaction=transaction_paiement,
                course=transaction_paiement.course,
                compte=compte,
                sens=sens,
                montant=montant,
                libelle=libelle[:200],
            )


# Paiement par le vendeur ------------------------------------------------


def initier_paiement(course_id, utilisateur, operateur, numero, cle_idempotence):
    existante = TransactionPaiement.objects.filter(
        cle_idempotence=cle_idempotence
    ).first()
    if existante:
        # Même clé = même demande rejouée (double appui, reprise réseau).
        if (
            str(existante.course_id) != str(course_id)
            or existante.initiee_par_id != utilisateur.id
        ):
            raise Conflit("Cette clé d'idempotence est déjà utilisée.")
        return existante

    prestataire = obtenir_prestataire()
    with transaction.atomic():
        course = (
            Course.objects.select_for_update(of=("self",))
            .select_related("vendeur")
            .get(pk=course_id)
        )
        if utilisateur.role != "vendeur" or course.vendeur.utilisateur_id != utilisateur.id:
            raise PermissionDenied("Seul le vendeur de la course peut la payer.")
        if course.paiement_confirme_le:
            raise Conflit("Cette course est déjà payée.")
        if course.statut != "acceptee" or not course.livreur_id:
            raise serializers.ValidationError(
                "Le paiement se fait après l'acceptation par un livreur."
            )
        en_cours = course.transactions.filter(
            type="paiement_vendeur", statut__in=TransactionPaiement.EN_COURS
        ).first()
        if en_cours:
            return en_cours
        montants = montants_course(course, prestataire)
        try:
            with transaction.atomic():
                transaction_paiement = TransactionPaiement.objects.create(
                    course=course,
                    type="paiement_vendeur",
                    montant=montants["total_a_payer"],
                    frais=montants["frais"],
                    operateur=operateur,
                    numero=numero,
                    prestataire=prestataire.nom,
                    cle_idempotence=cle_idempotence,
                    initiee_par=utilisateur,
                )
        except IntegrityError as exc:
            raise Conflit() from exc

    resultat = _appeler(prestataire.initier_paiement, transaction_paiement)
    _enregistrer_ouverture(transaction_paiement, resultat)
    if transaction_paiement.statut == "en_attente":
        transaction_paiement = synchroniser_transaction(transaction_paiement.id)
    return transaction_paiement


def _appeler(operation, transaction_paiement):
    try:
        return operation(transaction_paiement)
    except Exception:  # Panne réseau ou réponse inattendue du prestataire.
        logger.exception(
            "Échec d'appel au prestataire pour la transaction %s.",
            transaction_paiement.id,
        )
        return ResultatPrestataire(
            statut=INDISPONIBLE, message="Prestataire de paiement indisponible."
        )


def _enregistrer_ouverture(transaction_paiement, resultat):
    transaction_paiement.reference_prestataire = resultat.reference or None
    # Seul un refus explicite clôt l'opération. Sans réponse (délai dépassé),
    # le prestataire a peut-être exécuté l'ordre : l'opération reste en
    # attente et sera relue grâce à sa référence marchand (son identifiant).
    transaction_paiement.statut = (
        "echouee" if resultat.statut == "echouee" else "en_attente"
    )
    transaction_paiement.message = resultat.message[:255]
    transaction_paiement.save(
        update_fields=["reference_prestataire", "statut", "message", "modifie_le"]
    )


# Synchronisation --------------------------------------------------------


def synchroniser_transaction(transaction_id):
    """Relit l'état chez le prestataire et l'applique une seule fois.

    Idempotent : une notification rejouée, retardée ou reçue dans le
    désordre ne peut ni confirmer deux fois ni revenir sur un état final.
    """

    transaction_paiement = TransactionPaiement.objects.get(pk=transaction_id)
    if transaction_paiement.statut in TransactionPaiement.TERMINAUX:
        return transaction_paiement
    prestataire = obtenir_prestataire(transaction_paiement.prestataire)
    resultat = _appeler(prestataire.verifier, transaction_paiement)
    if resultat.statut == INDISPONIBLE:
        # Indisponibilité : l'état reste en attente, une relecture suivra.
        return transaction_paiement

    remboursement_requis = False
    with transaction.atomic():
        transaction_paiement = TransactionPaiement.objects.select_for_update().get(
            pk=transaction_id
        )
        if transaction_paiement.statut in TransactionPaiement.TERMINAUX:
            return transaction_paiement
        if resultat.statut == "confirmee":
            if resultat.montant is None or resultat.devise is None:
                # Réponse incomplète : jamais de confirmation par défaut.
                logger.error(
                    "Confirmation sans montant ni devise pour %s : relecture requise.",
                    transaction_paiement.id,
                )
            elif (
                resultat.montant != transaction_paiement.montant
                or resultat.devise != transaction_paiement.devise
            ):
                logger.error(
                    "Montant incohérent pour %s : attendu %s %s, constaté %s %s.",
                    transaction_paiement.id,
                    transaction_paiement.montant,
                    transaction_paiement.devise,
                    resultat.montant,
                    resultat.devise,
                )
                _clore(transaction_paiement, "echouee", "Montant constaté incohérent.")
            else:
                remboursement_requis = _confirmer(transaction_paiement)
        elif resultat.statut in {"echouee", "annulee"}:
            _clore(transaction_paiement, resultat.statut, resultat.message)
        elif (
            resultat.statut == INCONNUE
            and transaction_paiement.cree_le < timezone.now() - DELAI_OPERATION_INCONNUE
        ):
            # Le prestataire n'a jamais reçu l'ordre : il n'a rien exécuté.
            _clore(
                transaction_paiement,
                "annulee",
                "Opération jamais reçue par le prestataire.",
            )
    if remboursement_requis:
        declencher_remboursement(transaction_paiement.course_id)
    return transaction_paiement


def _clore(transaction_paiement, statut, message=""):
    transaction_paiement.statut = statut
    transaction_paiement.message = (message or "")[:255]
    transaction_paiement.save(update_fields=["statut", "message", "modifie_le"])
    if transaction_paiement.type == "versement_livreur":
        logger.error("Versement en échec pour la transaction %s.", transaction_paiement.id)


def _confirmer(transaction_paiement):
    """Applique la confirmation ; renvoie True si un remboursement s'impose."""

    maintenant = timezone.now()
    transaction_paiement.statut = "confirmee"
    transaction_paiement.confirmee_le = maintenant
    transaction_paiement.save(update_fields=["statut", "confirmee_le", "modifie_le"])
    course = (
        Course.objects.select_for_update(of=("self",))
        .select_related("vendeur__utilisateur", "livreur__utilisateur")
        .get(pk=transaction_paiement.course_id)
    )
    montant = transaction_paiement.montant

    if transaction_paiement.type == "paiement_vendeur":
        prix = montant - transaction_paiement.frais
        _ecrire(
            transaction_paiement,
            [
                ("tresorerie", "debit", montant, f"Paiement de {course.reference}"),
                ("fonds_courses", "credit", prix, f"Prix de {course.reference}"),
                (
                    "frais_prestataire",
                    "credit",
                    transaction_paiement.frais,
                    f"Frais refacturés {course.reference}",
                ),
            ],
        )
        course.paiement_confirme_le = maintenant
        course.methode_paiement = transaction_paiement.operateur
        course.save(update_fields=["paiement_confirme_le", "methode_paiement", "date_modification"])
        course.paiements.filter(type="livraison").update(
            statut="paye",
            paye_le=maintenant,
            methode=transaction_paiement.operateur,
            reference=transaction_paiement.reference_prestataire or "",
        )
        if course.statut in STATUTS_ANNULES:
            # Course annulée pendant que le vendeur payait : remboursement.
            return True
        notifier(
            course.vendeur.utilisateur,
            "Paiement confirmé",
            f"Votre paiement de {montant} FCFA pour {course.reference} est confirmé.",
            "paiement",
            {"course_id": str(course.id)},
        )
        if course.livreur_id:
            notifier(
                course.livreur.utilisateur,
                "Course payée",
                f"{course.reference} est payée : vous pouvez partir vers le retrait.",
                "paiement",
                {"course_id": str(course.id)},
            )

    elif transaction_paiement.type == "versement_livreur":
        commission = int(course.commission_wona)
        _ecrire(
            transaction_paiement,
            [
                ("fonds_courses", "debit", montant + commission, f"Clôture {course.reference}"),
                ("tresorerie", "credit", montant, f"Versement livreur {course.reference}"),
                ("commission_wona", "credit", commission, f"Commission {course.reference}"),
            ],
        )
        course.paiements.filter(type="commission").update(
            statut="paye", paye_le=maintenant
        )
        if course.livreur_id:
            notifier(
                course.livreur.utilisateur,
                "Paiement reçu",
                f"{montant} FCFA ont été versés sur votre compte pour {course.reference}.",
                "paiement",
                {"course_id": str(course.id)},
            )

    elif transaction_paiement.type == "remboursement_vendeur":
        _ecrire(
            transaction_paiement,
            [
                ("fonds_courses", "debit", montant, f"Remboursement {course.reference}"),
                ("tresorerie", "credit", montant, f"Remboursement {course.reference}"),
            ],
        )
        course.paiements.filter(type="livraison").update(statut="rembourse")
        notifier(
            course.vendeur.utilisateur,
            "Remboursement effectué",
            f"{montant} FCFA vous ont été remboursés pour {course.reference}.",
            "paiement",
            {"course_id": str(course.id)},
        )
    return False


# Versement et remboursement ---------------------------------------------


def _ouvrir_sortie(course_id, type_operation, controler, beneficiaire):
    """Crée une opération sortante (versement ou remboursement) si permise.

    Un bénéficiaire sans compte utilisable donne une opération close en
    échec : elle reste visible au rapprochement et peut être relancée.
    """

    prestataire = obtenir_prestataire()
    with transaction.atomic():
        course = (
            Course.objects.select_for_update(of=("self",))
            .select_related("livreur", "vendeur")
            .get(pk=course_id)
        )
        if not course.paiement_confirme_le:
            return None
        if course.transactions.filter(
            type__in=["versement_livreur", "remboursement_vendeur"],
            statut__in=TransactionPaiement.EN_COURS | {"confirmee"},
        ).exists():
            # Fonds déjà en cours de sortie ou sortis : jamais deux fois.
            return None
        controler(course)
        montant, debit_fonds, operateur, numero, blocage = beneficiaire(course)
        if solde_fonds_course(course) < debit_fonds:
            logger.error("Fonds insuffisants pour %s (%s).", course.reference, type_operation)
            return None
        transaction_paiement = TransactionPaiement.objects.create(
            course=course,
            type=type_operation,
            montant=montant,
            operateur=operateur,
            numero=numero,
            prestataire=prestataire.nom,
            cle_idempotence=f"{type_operation}-{uuid.uuid4().hex}",
        )
        if blocage:
            # Rien ne part : l'opération reste visible pour une relance.
            _clore(transaction_paiement, "echouee", blocage)
            return transaction_paiement

    operation = (
        prestataire.verser
        if type_operation == "versement_livreur"
        else prestataire.rembourser
    )
    resultat = _appeler(operation, transaction_paiement)
    _enregistrer_ouverture(transaction_paiement, resultat)
    if transaction_paiement.statut == "en_attente":
        transaction_paiement = synchroniser_transaction(transaction_paiement.id)
    return transaction_paiement


def declencher_versement(course_id, autoriser_litige=False):
    """Verse au livreur prix − commission après une livraison confirmée."""

    def controler(course):
        statuts = {"livree"} | ({"litige"} if autoriser_litige else set())
        if course.statut not in statuts or not course.livreur_id:
            raise serializers.ValidationError(
                "Le versement suit une livraison confirmée."
            )

    def beneficiaire(course):
        livreur = course.livreur
        blocage = ""
        if not livreur.numero_mobile_money:
            blocage = "Le livreur n'a pas de compte Mobile Money."
        elif not livreur.mobile_money_verifie:
            blocage = "Compte Mobile Money du livreur non vérifié."
        prix = int(course.prix_livraison)
        return (
            prix - int(course.commission_wona),
            prix,
            livreur.operateur_mobile_money or "mixx",
            livreur.numero_mobile_money,
            blocage,
        )

    return _ouvrir_sortie(course_id, "versement_livreur", controler, beneficiaire)


def declencher_remboursement(course_id, autoriser_litige=False):
    """Rembourse au vendeur le prix de la course (D-06 : les frais du
    prestataire ne sont pas remboursés, aucune indemnité livreur)."""

    def controler(course):
        statuts = (
            STATUTS_ANNULES
            | {"echouee"}
            | ({"litige"} if autoriser_litige else set())
        )
        if course.statut not in statuts:
            raise serializers.ValidationError(
                "Le remboursement suit une annulation ou une décision de litige."
            )

    def beneficiaire(course):
        paiement = course.transactions.get(
            type="paiement_vendeur", statut="confirmee"
        )
        prix = paiement.montant - paiement.frais
        return prix, prix, paiement.operateur, paiement.numero, ""

    return _ouvrir_sortie(course_id, "remboursement_vendeur", controler, beneficiaire)
