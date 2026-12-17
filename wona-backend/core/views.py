from datetime import timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import connection
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import Utilisateur
from accounts.validators import normaliser_telephone
from courses.models import Course, HistoriqueStatut, Paiement, Signalement
from courses.services import liberer_livreur
from livreurs.models import Document, Livreur
from paiements.models import EcritureComptable, TransactionPaiement
from paiements.prestataires.simule import PrestataireSimule
from paiements.serializers import AdminTransactionPaiementSerializer
from paiements.services import (
    declencher_remboursement,
    declencher_versement,
    synchroniser_transaction,
)

from .models import JournalAudit, ParametresPlateforme, Zone
from .serializers import (
    AdminCourseSerializer,
    AdminDocumentSerializer,
    AdminLivreurSerializer,
    AdminPaiementSerializer,
    AdminSignalementSerializer,
    AdminUtilisateurSerializer,
    ParametresPlateformeSerializer,
    ZoneSerializer,
)
from .utils import journaliser, notifier


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            connection.ensure_connection()
        except Exception:
            return Response(
                {"status": "indisponible", "service": "wona-api"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"status": "ok", "service": "wona-api"})


class TableauDeBordAdminView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        aujourd_hui = timezone.localdate()
        courses = Course.objects.all()
        return Response(
            {
                "utilisateurs": Utilisateur.objects.filter(is_staff=False).count(),
                "vendeurs": Utilisateur.objects.filter(role="vendeur", is_active=True).count(),
                "livreurs": Livreur.objects.count(),
                "livreurs_en_attente": Livreur.objects.filter(
                    statut_verification="en_attente"
                ).count(),
                "courses_total": courses.count(),
                "courses_actives": courses.exclude(
                    statut__in=Course.STATUTS_TERMINAUX
                ).exclude(statut="brouillon").count(),
                "courses_livrees_aujourdhui": courses.filter(
                    statut="livree", livree_le__date=aujourd_hui
                ).count(),
                "litiges_ouverts": Signalement.objects.filter(
                    statut__in=["ouvert", "en_cours"]
                ).count(),
                "volume_livraisons": courses.filter(statut="livree").aggregate(
                    total=Sum("prix_livraison")
                )["total"]
                or 0,
                "repartition_statuts": list(
                    courses.values("statut")
                    .annotate(total=Count("id"))
                    .order_by("statut")
                ),
            }
        )


class AdminUtilisateurViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminUtilisateurSerializer
    queryset = Utilisateur.objects.filter(is_staff=False).order_by("-date_joined")
    search_fields = ["telephone", "nom_complet"]

    @action(detail=True, methods=["post"])
    def suspendre(self, request, pk=None):
        utilisateur = self.get_object()
        utilisateur.is_active = False
        utilisateur.save(update_fields=["is_active"])
        journaliser(request, "utilisateur.suspendu", utilisateur)
        notifier(
            utilisateur,
            "Compte Wona suspendu",
            "Votre compte a été suspendu. Contactez le support Wona.",
            "compte",
        )
        return Response(self.get_serializer(utilisateur).data)

    @action(detail=True, methods=["post"])
    def reactiver(self, request, pk=None):
        utilisateur = self.get_object()
        utilisateur.is_active = True
        utilisateur.save(update_fields=["is_active"])
        journaliser(request, "utilisateur.reactive", utilisateur)
        notifier(
            utilisateur,
            "Compte Wona réactivé",
            "Votre compte est de nouveau actif.",
            "compte",
        )
        return Response(self.get_serializer(utilisateur).data)


class AdminLivreurViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminLivreurSerializer
    queryset = (
        Livreur.objects.select_related("utilisateur")
        .prefetch_related("documents")
        .order_by("-date_inscription")
    )

    def _changer_statut(self, request, livreur, nouveau_statut):
        commentaire = str(request.data.get("commentaire", "")).strip()[:500]
        livreur.statut_verification = nouveau_statut
        livreur.commentaire_verification = commentaire
        livreur.verifie_par = request.user
        livreur.verifie_le = timezone.now()
        if nouveau_statut != "valide":
            livreur.statut_disponibilite = "hors_ligne"
        livreur.save(
            update_fields=[
                "statut_verification",
                "commentaire_verification",
                "verifie_par",
                "verifie_le",
                "statut_disponibilite",
            ]
        )
        journaliser(request, f"livreur.{nouveau_statut}", livreur)
        notifier(
            livreur.utilisateur,
            "Mise à jour de votre dossier livreur",
            (
                "Votre compte livreur est validé. Vous pouvez passer disponible."
                if nouveau_statut == "valide"
                else commentaire
                or f"Votre dossier livreur est maintenant « {nouveau_statut} »."
            ),
            "validation_livreur",
            {"statut": nouveau_statut},
        )
        return Response(self.get_serializer(livreur).data)

    @action(detail=True, methods=["post"])
    def valider(self, request, pk=None):
        livreur = self.get_object()
        types_requis = {
            "cni",
            "permis",
            "carte_grise",
            "photo_livreur",
            "photo_vehicule",
        }
        types_valides = set(
            livreur.documents.filter(statut="valide").values_list(
                "type", flat=True
            )
        )
        manquants = types_requis - types_valides
        if manquants:
            return Response(
                {
                    "documents": [
                        "Tous les documents requis doivent être validés avant "
                        "l'activation du livreur."
                    ],
                    "types_manquants": sorted(manquants),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not livreur.numero_mobile_money:
            return Response(
                {
                    "numero_mobile_money": [
                        "Le livreur doit renseigner son compte Mobile Money : "
                        "il y reçoit le paiement de ses courses."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Le numéro n'est vérifié que si l'admin confirme celui qu'il a vu :
        # un changement de dernière minute par le livreur ne passe pas.
        if self._numero_confirme(request, livreur):
            self._marquer_mobile_money_verifie(livreur)
        return self._changer_statut(request, livreur, "valide")

    @staticmethod
    def _numero_confirme(request, livreur):
        numero = str(request.data.get("numero_mobile_money", "")).strip()
        try:
            return bool(numero) and normaliser_telephone(numero) == livreur.numero_mobile_money
        except DjangoValidationError:
            return False

    def _marquer_mobile_money_verifie(self, livreur):
        livreur.mobile_money_verifie = True
        livreur.mobile_money_verifie_le = timezone.now()
        livreur.save(update_fields=["mobile_money_verifie", "mobile_money_verifie_le"])

    @action(detail=True, methods=["post"])
    def valider_mobile_money(self, request, pk=None):
        livreur = self.get_object()
        if not livreur.numero_mobile_money:
            return Response(
                {"numero_mobile_money": ["Aucun compte Mobile Money renseigné."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not self._numero_confirme(request, livreur):
            return Response(
                {
                    "numero_mobile_money": [
                        "Le numéro confirmé ne correspond pas au compte enregistré."
                    ]
                },
                status=status.HTTP_409_CONFLICT,
            )
        self._marquer_mobile_money_verifie(livreur)
        journaliser(
            request,
            "livreur.mobile_money_verifie",
            livreur,
            {
                "operateur": livreur.operateur_mobile_money,
                "numero": livreur.numero_mobile_money,
            },
        )
        return Response(self.get_serializer(livreur).data)

    @action(detail=True, methods=["post"])
    def refuser(self, request, pk=None):
        return self._changer_statut(request, self.get_object(), "refuse")

    @action(detail=True, methods=["post"])
    def suspendre(self, request, pk=None):
        return self._changer_statut(request, self.get_object(), "suspendu")


class AdminDocumentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminDocumentSerializer
    queryset = Document.objects.select_related(
        "livreur", "livreur__utilisateur", "verifie_par"
    ).order_by("-date_televersement")

    @action(detail=True, methods=["post"])
    def examiner(self, request, pk=None):
        document = self.get_object()
        decision = request.data.get("statut")
        if decision not in {"valide", "refuse"}:
            return Response(
                {"statut": ["La décision doit être « valide » ou « refuse »."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        document.statut = decision
        document.commentaire_admin = str(request.data.get("commentaire", "")).strip()[:500]
        document.verifie_par = request.user
        document.verifie_le = timezone.now()
        document.save(
            update_fields=[
                "statut",
                "commentaire_admin",
                "verifie_par",
                "verifie_le",
            ]
        )
        journaliser(request, f"document.{decision}", document)
        notifier(
            document.livreur.utilisateur,
            f"Document {document.get_type_display()} examiné",
            document.commentaire_admin
            or f"Le document est maintenant « {document.get_statut_display()} ».",
            "validation_livreur",
            {"document_id": str(document.id), "statut": decision},
        )
        return Response(self.get_serializer(document).data)


class AdminCourseViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminCourseSerializer
    queryset = Course.objects.select_related(
        "vendeur",
        "vendeur__utilisateur",
        "livreur",
        "livreur__utilisateur",
    ).order_by("-date_creation")

    def get_queryset(self):
        queryset = super().get_queryset()
        statut_course = self.request.query_params.get("statut")
        recherche = self.request.query_params.get("q")
        if statut_course:
            queryset = queryset.filter(statut=statut_course)
        if recherche:
            queryset = queryset.filter(
                Q(reference__icontains=recherche)
                | Q(destinataire_nom__icontains=recherche)
                | Q(adresse_depart__icontains=recherche)
                | Q(adresse_arrivee__icontains=recherche)
            )
        return queryset


    @action(detail=True, methods=["post"])
    def resoudre_litige(self, request, pk=None):
        """Issue d'un litige : versement au livreur ou remboursement."""

        course = self.get_object()
        decision = request.data.get("decision")
        motif = str(request.data.get("motif", "")).strip()[:500]
        if course.statut != "litige":
            return Response(
                {"statut": ["La course n'est pas en litige."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if decision not in {"verser_livreur", "rembourser_vendeur"} or len(motif) < 3:
            return Response(
                {
                    "decision": [
                        "Indiquez « verser_livreur » ou « rembourser_vendeur » "
                        "et un motif."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not course.paiement_confirme_le:
            return Response(
                {"paiement": ["Aucun paiement confirmé pour cette course."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        operation = (
            declencher_versement
            if decision == "verser_livreur"
            else declencher_remboursement
        )
        transaction_paiement = operation(course.id, autoriser_litige=True)
        if transaction_paiement is None:
            return Response(
                {"paiement": ["Les fonds de cette course ont déjà été reversés."]},
                status=status.HTTP_409_CONFLICT,
            )
        if decision == "verser_livreur":
            nouveau_statut = "livree"
            maintenant = timezone.now()
            course.statut = nouveau_statut
            course.livree_le = maintenant
            course.date_livraison = maintenant
            course.save(
                update_fields=[
                    "statut",
                    "livree_le",
                    "date_livraison",
                    "date_modification",
                ]
            )
            message = (
                f"Le litige sur {course.reference} est clos : la livraison est "
                "validée et le versement au livreur est déclenché."
            )
        else:
            nouveau_statut = "echouee"
            course.statut = nouveau_statut
            course.save(update_fields=["statut", "date_modification"])
            message = (
                f"Le litige sur {course.reference} est clos : la course est "
                "échouée et le remboursement du vendeur est déclenché."
            )
        liberer_livreur(course)
        HistoriqueStatut.objects.create(
            course=course,
            utilisateur=request.user,
            ancien_statut="litige",
            nouveau_statut=nouveau_statut,
            commentaire=f"Litige tranché ({decision}) : {motif}",
        )
        destinataires = {course.vendeur.utilisateur_id: course.vendeur.utilisateur}
        if course.livreur_id:
            destinataires[course.livreur.utilisateur_id] = course.livreur.utilisateur
        for destinataire in destinataires.values():
            notifier(
                destinataire,
                "Litige tranché",
                message,
                "course",
                {"course_id": str(course.id), "statut": nouveau_statut},
            )
        journaliser(
            request,
            "course.litige_resolu",
            course,
            {"decision": decision, "motif": motif, "statut": nouveau_statut},
        )
        return Response(AdminTransactionPaiementSerializer(transaction_paiement).data)


class AdminTransactionPaiementViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminTransactionPaiementSerializer

    def get_queryset(self):
        queryset = TransactionPaiement.objects.select_related("course")
        for champ in ("statut", "type", "course"):
            valeur = self.request.query_params.get(champ)
            if valeur:
                queryset = queryset.filter(**{champ: valeur})
        return queryset

    @action(detail=True, methods=["post"])
    def simuler(self, request, pk=None):
        """Pilote sans argent réel : l'admin joue la décision du prestataire."""

        transaction_paiement = self.get_object()
        decision = request.data.get("statut")
        if transaction_paiement.prestataire != PrestataireSimule.nom:
            return Response(
                {"prestataire": ["Réservé au prestataire simulé."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if decision not in {"confirmee", "echouee"}:
            return Response(
                {"statut": ["Indiquez « confirmee » ou « echouee »."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        PrestataireSimule.definir_etat(transaction_paiement.reference_prestataire, decision)
        journaliser(request, f"paiement.simule_{decision}", transaction_paiement)
        transaction_paiement = synchroniser_transaction(transaction_paiement.id)
        return Response(self.get_serializer(transaction_paiement).data)

    @action(detail=True, methods=["post"])
    def synchroniser(self, request, pk=None):
        transaction_paiement = synchroniser_transaction(self.get_object().id)
        journaliser(request, "paiement.synchronise", transaction_paiement)
        return Response(self.get_serializer(transaction_paiement).data)

    @action(detail=True, methods=["post"])
    def relancer(self, request, pk=None):
        """Nouvelle tentative après un échec confirmé (versement ou
        remboursement). Une opération sans réponse du prestataire reste « en
        attente » et ne peut pas être relancée : pas de double sortie."""

        echec = self.get_object()
        operations = {
            "versement_livreur": declencher_versement,
            "remboursement_vendeur": declencher_remboursement,
        }
        if echec.type not in operations or echec.statut != "echouee":
            return Response(
                {"statut": ["Seul un versement ou un remboursement échoué se relance."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        nouvelle = operations[echec.type](
            echec.course_id, autoriser_litige=echec.course.statut == "litige"
        )
        if nouvelle is None:
            return Response(
                {"statut": ["Un versement est déjà en cours ou effectué."]},
                status=status.HTTP_409_CONFLICT,
            )
        journaliser(request, f"paiement.{echec.type}_relance", nouvelle)
        return Response(self.get_serializer(nouvelle).data, status=status.HTTP_201_CREATED)


def sorties_confirmees(type_operation):
    return TransactionPaiement.objects.filter(
        type=type_operation, statut="confirmee"
    ).values("course_id")


class RapprochementView(APIView):
    """Soldes du grand livre et anomalies à traiter."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        soldes = {}
        for ligne in EcritureComptable.objects.values("compte", "sens").annotate(
            total=Sum("montant")
        ):
            signe = 1 if ligne["sens"] == "credit" else -1
            soldes[ligne["compte"]] = soldes.get(ligne["compte"], 0) + signe * ligne["total"]
        limite = timezone.now() - timedelta(minutes=30)
        return Response(
            {
                "soldes": soldes,
                "transactions_par_statut": dict(
                    TransactionPaiement.objects.values_list("statut")
                    .annotate(nombre=Count("id"))
                    .order_by()
                ),
                "paiements_en_attente_anciens": TransactionPaiement.objects.filter(
                    statut__in=TransactionPaiement.EN_COURS, cree_le__lt=limite
                ).count(),
                "versements_echoues": TransactionPaiement.objects.filter(
                    type="versement_livreur", statut="echouee"
                ).count(),
                "remboursements_echoues": TransactionPaiement.objects.filter(
                    type="remboursement_vendeur", statut="echouee"
                ).count(),
                "courses_livrees_non_versees": Course.objects.filter(
                    statut="livree", paiement_confirme_le__isnull=False
                )
                .exclude(pk__in=sorties_confirmees("versement_livreur"))
                .count(),
                "courses_annulees_non_remboursees": Course.objects.filter(
                    statut__in=["annulee_vendeur", "annulee_livreur"],
                    paiement_confirme_le__isnull=False,
                )
                .exclude(pk__in=sorties_confirmees("remboursement_vendeur"))
                .count(),
            }
        )


class AdminSignalementViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminSignalementSerializer
    queryset = Signalement.objects.select_related(
        "course", "auteur", "assigne_a"
    ).order_by("-date_creation")

    @action(detail=True, methods=["post"])
    def traiter(self, request, pk=None):
        signalement = self.get_object()
        nouveau_statut = request.data.get("statut")
        if nouveau_statut not in {"en_cours", "resolu", "rejete"}:
            return Response(
                {"statut": ["Statut de traitement invalide."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        signalement.statut = nouveau_statut
        signalement.assigne_a = request.user
        signalement.resolution = str(request.data.get("resolution", "")).strip()[:2000]
        if nouveau_statut in {"resolu", "rejete"}:
            signalement.resolu_le = timezone.now()
        signalement.save()
        journaliser(request, f"signalement.{nouveau_statut}", signalement)
        return Response(self.get_serializer(signalement).data)


class AdminPaiementViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = AdminPaiementSerializer
    queryset = Paiement.objects.select_related("course").order_by("-date_creation")

    @action(detail=True, methods=["post"])
    def mettre_a_jour(self, request, pk=None):
        paiement = self.get_object()
        if paiement.type != "encaissement":
            # Prix de livraison et commission suivent les transactions
            # vérifiées auprès du prestataire : jamais une saisie manuelle.
            return Response(
                {
                    "type": [
                        "Seul le montant encaissé à la livraison se rapproche "
                        "manuellement ; les paiements Mobile Money sont vérifiés "
                        "auprès du prestataire."
                    ]
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        nouveau_statut = request.data.get("statut")
        statuts_valides = {value for value, _ in Paiement.STATUTS}
        if nouveau_statut not in statuts_valides:
            return Response(
                {"statut": ["Statut de paiement invalide."]},
                status=status.HTTP_400_BAD_REQUEST,
            )
        paiement.statut = nouveau_statut
        paiement.reference = str(request.data.get("reference", "")).strip()[:120]
        paiement.paye_le = (
            timezone.now() if nouveau_statut == "paye" else None
        )
        paiement.save(update_fields=["statut", "reference", "paye_le"])
        journaliser(request, f"paiement.{nouveau_statut}", paiement)
        destinataires = [paiement.course.vendeur.utilisateur]
        if paiement.course.livreur_id:
            destinataires.append(paiement.course.livreur.utilisateur)
        for utilisateur in destinataires:
            notifier(
                utilisateur,
                "Paiement mis à jour",
                (
                    f"Le paiement « {paiement.get_type_display()} » de "
                    f"{paiement.course.reference} est maintenant "
                    f"« {paiement.get_statut_display()} »."
                ),
                "paiement",
                {
                    "course_id": str(paiement.course_id),
                    "paiement_id": str(paiement.id),
                    "statut": nouveau_statut,
                },
            )
        return Response(self.get_serializer(paiement).data)


class ZoneViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = ZoneSerializer
    queryset = Zone.objects.all()


class ParametresPlateformeView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        return Response(
            ParametresPlateformeSerializer(ParametresPlateforme.charger()).data
        )

    def patch(self, request):
        instance = ParametresPlateforme.charger()
        serializer = ParametresPlateformeSerializer(
            instance, data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        journaliser(request, "parametres.modifies", instance)
        return Response(serializer.data)
