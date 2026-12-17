from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count, Q
from django.utils import timezone
from rest_framework import serializers

from core.models import ParametresPlateforme
from core.utils import journaliser, journaliser_systeme, notifier
from livreurs.models import Livreur

from .models import Course, HistoriqueStatut, Paiement


PIN_MAX_ECHECS = 5

TRANSITIONS_AUTORISEES = {
    "brouillon": {"en_attente", "annulee_vendeur", "litige"},
    "en_attente": {"acceptee", "annulee_vendeur", "litige"},
    "acceptee": {
        "en_route_retrait", "annulee_vendeur", "annulee_livreur", "litige"
    },
    "en_route_retrait": {
        "arrive_retrait", "annulee_vendeur", "annulee_livreur", "litige"
    },
    "arrive_retrait": {
        "colis_recupere", "annulee_vendeur", "annulee_livreur", "litige"
    },
    "colis_recupere": {"en_livraison", "echec", "litige"},
    "en_livraison": {"livree", "echec", "litige"},
    "echec": {"en_livraison", "litige"},
}


def est_participant(course, user):
    """Vendeur propriétaire, livreur assigné ou administrateur."""

    return bool(
        user.is_staff
        or (user.role == "vendeur" and course.vendeur.utilisateur_id == user.id)
        or (
            user.role == "livreur"
            and course.livreur_id
            and course.livreur.utilisateur_id == user.id
        )
    )


def creer_historique(course, utilisateur, ancien, nouveau, commentaire=""):
    return HistoriqueStatut.objects.create(
        course=course,
        utilisateur=utilisateur,
        ancien_statut=ancien,
        nouveau_statut=nouveau,
        commentaire=commentaire[:500],
    )


def notifier_livreurs_disponibles(course, exclure_livreur_id=None):
    """Signale une nouvelle course aux livreurs validés et disponibles."""

    livreurs = (
        Livreur.objects.filter(
            statut_verification="valide",
            statut_disponibilite="disponible",
            utilisateur__is_active=True,
        )
        .select_related("utilisateur")
    )
    if exclure_livreur_id:
        livreurs = livreurs.exclude(pk=exclure_livreur_id)
    trajet = f"{course.zone_depart or 'Départ'} → {course.zone_arrivee or 'Arrivée'}"
    description = (course.description_colis or "").strip()[:80]
    message = f"{trajet} · {int(course.prix_livraison)} FCFA — {description}"
    for livreur in livreurs:
        notifier(
            livreur.utilisateur,
            "Nouvelle livraison disponible",
            message,
            "course",
            {"course_id": str(course.id)},
        )


def calculer_commission(prix_livraison):
    params = ParametresPlateforme.charger()
    commission = max(
        Decimal(params.commission_fixe),
        Decimal(prix_livraison) * params.commission_pourcentage / 100,
    )
    return commission.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def creer_paiements(course):
    """Crée les lignes de suivi et fige la commission sur la course."""

    if not course.commission_wona:
        course.commission_wona = calculer_commission(course.prix_livraison)
        course.save(update_fields=["commission_wona"])
    Paiement.objects.get_or_create(
        course=course,
        type="livraison",
        defaults={"montant": course.prix_livraison, "methode": course.methode_paiement},
    )
    if course.montant_a_recuperer:
        Paiement.objects.get_or_create(
            course=course,
            type="encaissement",
            defaults={
                "montant": course.montant_a_recuperer,
                "methode": course.methode_paiement,
            },
        )
    Paiement.objects.get_or_create(
        course=course,
        type="commission",
        defaults={"montant": course.commission_wona, "methode": course.methode_paiement},
    )


def actualiser_paiements(course):
    """Aligne les montants suivis après une modification de la course.

    Appelé uniquement tant que la course n'a ni livreur ni paiement : les
    montants sont alors encore libres.
    """

    course.commission_wona = calculer_commission(course.prix_livraison)
    course.save(update_fields=["commission_wona"])
    course.paiements.filter(type="livraison").update(montant=course.prix_livraison)
    course.paiements.filter(type="commission").update(montant=course.commission_wona)
    if course.montant_a_recuperer:
        Paiement.objects.update_or_create(
            course=course,
            type="encaissement",
            defaults={"montant": course.montant_a_recuperer},
        )
    else:
        course.paiements.filter(type="encaissement", statut="non_paye").delete()


@transaction.atomic
def accepter_course(course_id, request):
    livreur = (
        request.user.livreur.__class__.objects.select_for_update()
        .select_related("utilisateur")
        .get(pk=request.user.livreur.pk)
    )
    if (
        livreur.statut_verification != "valide"
        or livreur.statut_disponibilite != "disponible"
        or not livreur.utilisateur.is_active
    ):
        raise serializers.ValidationError(
            "Le livreur doit être validé et disponible."
        )
    course = Course.objects.select_for_update(of=("self",)).select_related(
        "vendeur__utilisateur"
    ).get(pk=course_id)
    if course.statut != "en_attente" or course.livreur_id is not None:
        raise serializers.ValidationError("Cette livraison n'est plus disponible.")
    if Course.objects.filter(
        livreur=livreur,
        statut__in=[
            "acceptee",
            "en_route_retrait",
            "arrive_retrait",
            "colis_recupere",
            "en_livraison",
        ],
    ).exists():
        raise serializers.ValidationError(
            "Terminez votre livraison active avant d'en accepter une autre."
        )

    ancien = course.statut
    course.livreur = livreur
    course.statut = "acceptee"
    course.acceptee_le = timezone.now()
    course.save(update_fields=["livreur", "statut", "acceptee_le", "date_modification"])
    livreur.statut_disponibilite = "en_livraison"
    livreur.save(update_fields=["statut_disponibilite"])
    creer_historique(course, request.user, ancien, course.statut)
    notifier(
        course.vendeur.utilisateur,
        "Un livreur a accepté votre demande",
        f"{livreur.nom} prend en charge la livraison {course.reference}.",
        "course",
        {"course_id": str(course.id), "statut": course.statut},
    )
    journaliser(request, "course.acceptee", course)
    return course


@transaction.atomic
def changer_statut_course(course_id, request, nouveau_statut, commentaire=""):
    course = Course.objects.select_for_update(of=("self",)).select_related(
        "vendeur__utilisateur", "livreur__utilisateur"
    ).get(pk=course_id)
    user = request.user
    est_vendeur = user.role == "vendeur" and course.vendeur.utilisateur_id == user.id
    est_livreur = (
        user.role == "livreur"
        and course.livreur_id
        and course.livreur.utilisateur_id == user.id
    )
    if not (est_vendeur or est_livreur or user.is_staff):
        raise serializers.ValidationError("Vous ne participez pas à cette livraison.")
    if (
        nouveau_statut not in TRANSITIONS_AUTORISEES.get(course.statut, set())
        and not user.is_staff
    ):
        raise serializers.ValidationError(
            f"Transition interdite : {course.statut} → {nouveau_statut}."
        )
    if nouveau_statut in {
        "en_route_retrait",
        "arrive_retrait",
        "colis_recupere",
        "en_livraison",
        "echec",
    } and not (est_livreur or user.is_staff):
        raise serializers.ValidationError(
            "Seul le livreur assigné peut effectuer cette étape."
        )
    if (
        nouveau_statut == "en_route_retrait"
        and not course.paiement_confirme_le
        and not user.is_staff
    ):
        raise serializers.ValidationError(
            "La course doit être payée par le vendeur avant le départ."
        )
    if nouveau_statut == "colis_recupere" and not course.remise_confirmee_par_vendeur:
        raise serializers.ValidationError(
            "Le vendeur doit d'abord confirmer la remise du colis."
        )
    if nouveau_statut == "livree":
        raise serializers.ValidationError(
            "Utilisez la confirmation par code PIN pour terminer la livraison."
        )
    if nouveau_statut.startswith("annulee"):
        if course.statut in {"colis_recupere", "en_livraison"}:
            raise serializers.ValidationError(
                "Après récupération, créez un incident ou un retour de colis."
            )
        attendu = "annulee_vendeur" if est_vendeur else "annulee_livreur"
        if nouveau_statut != attendu and not user.is_staff:
            raise serializers.ValidationError("Type d'annulation incorrect.")
        if not commentaire.strip():
            raise serializers.ValidationError(
                {"commentaire": "Le motif de l'annulation est obligatoire."}
            )

    ancien = course.statut
    if (
        nouveau_statut == "annulee_livreur"
        and ancien in {"acceptee", "en_route_retrait", "arrive_retrait"}
        and course.livreur_id
    ):
        return _republier_apres_desistement(course, request, ancien, commentaire)
    course.statut = nouveau_statut
    if ancien == "litige":
        # Réouverture par un administrateur : nouveau cycle de 5 essais PIN.
        course.pin_echecs = 0
    if nouveau_statut == "en_attente" and not course.publiee_le:
        course.publiee_le = timezone.now()
    elif nouveau_statut == "colis_recupere":
        course.recuperee_le = timezone.now()
    elif nouveau_statut == "echec":
        course.motif_echec = commentaire[:500]
    elif nouveau_statut.startswith("annulee"):
        course.motif_annulation = commentaire[:500]
    course.save()
    creer_historique(course, user, ancien, nouveau_statut, commentaire)
    if nouveau_statut in Course.STATUTS_TERMINAUX:
        liberer_livreur(course)
    if nouveau_statut == "en_attente" and ancien != "en_attente":
        notifier_livreurs_disponibles(course)

    if course.livreur_id:
        destinataires = {
            course.vendeur.utilisateur_id: course.vendeur.utilisateur,
            course.livreur.utilisateur_id: course.livreur.utilisateur,
        }
        destinataires.pop(user.id, None)
        for destinataire in destinataires.values():
            notifier(
                destinataire,
                "Mise à jour de la livraison",
                f"{course.reference} est maintenant « {course.get_statut_display()} ».",
                "course",
                {"course_id": str(course.id), "statut": course.statut},
            )
    journaliser(
        request,
        "course.statut_modifie",
        course,
        {"ancien": ancien, "nouveau": nouveau_statut},
    )
    return course


def _republier_apres_desistement(course, request, ancien, commentaire):
    """Un livreur se retire avant le retrait : la course repart en attente."""

    livreur = course.livreur
    course.livreur = None
    course.statut = "en_attente"
    course.acceptee_le = None
    course.publiee_le = timezone.now()
    course.remise_confirmee_par_vendeur = False
    course.remise_confirmee_le = None
    course.motif_annulation = ""
    course.save()
    Livreur.objects.filter(
        pk=livreur.pk, statut_disponibilite="en_livraison"
    ).update(statut_disponibilite="disponible")
    creer_historique(
        course,
        request.user,
        ancien,
        "en_attente",
        f"Désistement du livreur : {commentaire}",
    )
    notifier(
        course.vendeur.utilisateur,
        "Votre demande est de nouveau publiée",
        (
            f"{livreur.nom} s'est désisté de {course.reference}. "
            "La demande est de nouveau visible par les livreurs disponibles."
        ),
        "course",
        {"course_id": str(course.id), "statut": "en_attente"},
    )
    notifier_livreurs_disponibles(course, exclure_livreur_id=livreur.pk)
    journaliser(
        request,
        "course.republiee",
        course,
        {"ancien": ancien, "livreur_id": str(livreur.pk), "motif": commentaire},
    )
    return course


def liberer_livreur(course):
    """Rend le livreur disponible quand sa course sort des statuts actifs.

    Appelé dans la transaction qui termine la course : le livreur ne peut plus
    rester bloqué « en livraison » après une annulation ou un litige.
    """

    if course.livreur_id:
        Livreur.objects.filter(
            pk=course.livreur_id, statut_disponibilite="en_livraison"
        ).update(statut_disponibilite="disponible")


def confirmer_livraison_pin(course_id, request, pin, preuve=None):
    # L'erreur est levée hors de la transaction pour que le compteur d'échecs
    # (et l'éventuel passage en litige) soit bien enregistré.
    erreur, course = _confirmer_livraison_pin(course_id, request, pin, preuve)
    if erreur:
        raise serializers.ValidationError(erreur)
    return course


@transaction.atomic
def _confirmer_livraison_pin(course_id, request, pin, preuve=None):
    course = Course.objects.select_for_update(of=("self",)).select_related(
        "vendeur__utilisateur", "livreur__utilisateur"
    ).get(pk=course_id)
    if (
        request.user.role != "livreur"
        or not course.livreur_id
        or course.livreur.utilisateur_id != request.user.id
    ):
        raise serializers.ValidationError("Seul le livreur assigné peut confirmer.")
    if course.statut != "en_livraison":
        raise serializers.ValidationError(
            "La livraison doit être au statut « Livraison en cours »."
        )
    if not course.verifier_pin(pin):
        course.pin_echecs += 1
        course.save(update_fields=["pin_echecs", "date_modification"])
        restants = PIN_MAX_ECHECS - course.pin_echecs
        if restants > 0:
            return {"pin": f"Code PIN incorrect. Essais restants : {restants}."}, None
        _bloquer_apres_echecs_pin(course, request)
        return {
            "pin": (
                "Code PIN incorrect. Trop d'essais : la livraison est passée en "
                "litige et Wona va vérifier la situation."
            )
        }, None

    ancien = course.statut
    course.statut = "livree"
    course.livree_le = timezone.now()
    course.date_livraison = course.livree_le
    if preuve:
        course.preuve_livraison = preuve
    course.save()
    creer_historique(course, request.user, ancien, "livree", "PIN vérifié")
    liberer_livreur(course)
    # Plus de passage automatique à « payé » : le paiement est constaté auprès
    # du prestataire, le versement au livreur suit cette confirmation.
    notifier(
        course.vendeur.utilisateur,
        "Livraison terminée",
        f"Le colis {course.reference} a été remis avec succès.",
        "course",
        {"course_id": str(course.id), "statut": "livree"},
    )
    journaliser(request, "course.livree", course)
    return None, course


def _bloquer_apres_echecs_pin(course, request):
    ancien = course.statut
    course.statut = "litige"
    course.save(update_fields=["statut", "date_modification"])
    creer_historique(
        course,
        request.user,
        ancien,
        "litige",
        f"{PIN_MAX_ECHECS} codes PIN incorrects",
    )
    liberer_livreur(course)
    notifier(
        course.vendeur.utilisateur,
        "Livraison bloquée",
        (
            f"Trop de codes PIN incorrects pour {course.reference}. "
            "La livraison est passée en litige."
        ),
        "course",
        {"course_id": str(course.id), "statut": "litige"},
    )
    journaliser(
        request,
        "course.pin_bloque",
        course,
        {"echecs": course.pin_echecs},
    )


def recalculer_note(utilisateur):
    agregat = utilisateur.avis_recus.aggregate(
        moyenne=Avg("note"), nombre=Count("id")
    )
    profil = (
        utilisateur.livreur
        if utilisateur.role == "livreur"
        else utilisateur.vendeur
    )
    profil.note_moyenne = round(agregat["moyenne"] or 0, 2)
    profil.nombre_avis = agregat["nombre"] or 0
    profil.save(update_fields=["note_moyenne", "nombre_avis"])


def expirer_courses_en_attente():
    """Annule les demandes restées sans livreur au-delà du délai (D-05)."""

    seuil = timezone.now() - timedelta(
        minutes=settings.DELAI_EXPIRATION_COURSE_MIN
    )
    candidates = list(
        Course.objects.filter(statut="en_attente", livreur__isnull=True)
        .filter(
            Q(publiee_le__lte=seuil)
            | Q(publiee_le__isnull=True, date_creation__lte=seuil)
        )
        .values_list("pk", flat=True)
    )
    expirees = 0
    for course_id in candidates:
        with transaction.atomic():
            course = (
                Course.objects.select_for_update(of=("self",))
                .select_related("vendeur__utilisateur")
                .get(pk=course_id)
            )
            if course.statut != "en_attente" or course.livreur_id is not None:
                continue
            reference = course.publiee_le or course.date_creation
            if reference > seuil:
                continue
            ancien = course.statut
            course.statut = "annulee_vendeur"
            course.motif_annulation = (
                "Expirée : aucun livreur disponible dans le délai imparti."
            )
            course.save(
                update_fields=["statut", "motif_annulation", "date_modification"]
            )
            creer_historique(
                course,
                None,
                ancien,
                "annulee_vendeur",
                "Expiration automatique de la demande",
            )
            journaliser_systeme("course.expiree", course)
            notifier(
                course.vendeur.utilisateur,
                "Demande expirée",
                (
                    f"Aucun livreur n'a pris en charge {course.reference} dans "
                    "le délai imparti. La demande a été annulée."
                ),
                "course",
                {"course_id": str(course.id), "statut": course.statut},
            )
            expirees += 1
    return expirees


def liberer_courses_sans_arrivee():
    """Rend la course aux livreurs si le livreur n'arrive pas au retrait."""

    maintenant = timezone.now()
    seuil = maintenant - timedelta(minutes=settings.DELAI_ARRIVEE_RETRAIT_MIN)
    candidates = list(
        Course.objects.filter(
            statut__in=["acceptee", "en_route_retrait"],
            acceptee_le__isnull=False,
            acceptee_le__lte=seuil,
        ).values_list("pk", flat=True)
    )
    liberees = 0
    for course_id in candidates:
        with transaction.atomic():
            course = (
                Course.objects.select_for_update(of=("self",))
                .select_related("vendeur__utilisateur", "livreur__utilisateur")
                .get(pk=course_id)
            )
            if (
                course.statut not in {"acceptee", "en_route_retrait"}
                or not course.livreur_id
                or not course.acceptee_le
                or course.acceptee_le > seuil
            ):
                continue
            ancien = course.statut
            ancien_livreur = course.livreur
            course.livreur = None
            course.statut = "en_attente"
            course.acceptee_le = None
            course.publiee_le = maintenant
            course.remise_confirmee_par_vendeur = False
            course.remise_confirmee_le = None
            course.save()
            Livreur.objects.filter(
                pk=ancien_livreur.pk, statut_disponibilite="en_livraison"
            ).update(statut_disponibilite="disponible")
            creer_historique(
                course,
                None,
                ancien,
                "en_attente",
                "Délai d'arrivée au point de retrait dépassé",
            )
            journaliser_systeme(
                "course.delai_retrait_depasse",
                course,
                {"livreur_id": str(ancien_livreur.pk)},
            )
            notifier(
                course.vendeur.utilisateur,
                "Recherche d'un nouveau livreur",
                (
                    f"{ancien_livreur.nom} n'est pas arrivé au point de retrait "
                    f"à temps pour {course.reference}. La demande est de "
                    "nouveau proposée aux livreurs disponibles."
                ),
                "course",
                {"course_id": str(course.id), "statut": "en_attente"},
            )
            notifier(
                ancien_livreur.utilisateur,
                "Course retirée",
                (
                    f"Vous n'êtes pas arrivé au point de retrait à temps pour "
                    f"{course.reference}. La course a été remise aux livreurs "
                    "disponibles."
                ),
                "course",
                {"course_id": str(course.id), "statut": "en_attente"},
            )
            notifier_livreurs_disponibles(
                course, exclure_livreur_id=ancien_livreur.pk
            )
            liberees += 1
    return liberees
