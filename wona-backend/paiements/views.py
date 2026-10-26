import json
import logging
import uuid

from django.conf import settings
from django.db import IntegrityError
from django.http import Http404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from core.utils import adresse_ip

from .models import EvenementWebhook, TransactionPaiement
from .prestataires import NotificationInvalide, obtenir_prestataire
from .services import synchroniser_transaction


logger = logging.getLogger(__name__)


def trouver_transaction(prestataire, reference):
    """Par référence du prestataire, sinon par référence marchand (l'id)."""

    transaction_paiement = TransactionPaiement.objects.filter(
        prestataire=prestataire, reference_prestataire=reference
    ).first()
    if transaction_paiement is None:
        try:
            transaction_paiement = TransactionPaiement.objects.filter(
                prestataire=prestataire, pk=uuid.UUID(reference)
            ).first()
        except ValueError:
            return None
    return transaction_paiement


class NotificationPrestataireView(APIView):
    """Réception des notifications du prestataire de paiement.

    La notification n'est qu'un signal : l'état est toujours relu auprès du
    prestataire. Une notification rejouée est acquittée sans effet.
    """

    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "webhook"

    def post(self, request, prestataire):
        if prestataire != settings.PAIEMENT_PRESTATAIRE:
            raise Http404
        try:
            donnees = obtenir_prestataire(prestataire).lire_notification(request)
        except NotificationInvalide as exc:
            # Rien n'est stocké pour une requête non authentifiée : impossible
            # de remplir la base en envoyant de faux messages.
            logger.warning(
                "Notification %s refusée depuis %s : %s",
                prestataire,
                adresse_ip(request),
                exc,
            )
            return Response(
                {"detail": "Notification refusée."}, status=status.HTTP_400_BAD_REQUEST
            )

        cle = {
            "prestataire": prestataire,
            "identifiant_evenement": donnees["identifiant_evenement"],
            "signature_valide": True,
        }
        try:
            evenement, cree = EvenementWebhook.objects.get_or_create(
                **cle,
                defaults={
                    "charge_utile": json.loads(
                        json.dumps(donnees["charge_utile"], default=str)
                    ),
                    "adresse_ip": adresse_ip(request),
                },
            )
        except IntegrityError:
            # Même événement reçu deux fois au même instant.
            evenement, cree = EvenementWebhook.objects.get(**cle), False
        if not cree and evenement.traite_le:
            return Response({"statut": "deja_traite"})

        transaction_paiement = trouver_transaction(prestataire, donnees["reference"])
        if transaction_paiement is None:
            # Non marqué traité : une nouvelle notification sera exploitée.
            evenement.resultat = "transaction_inconnue"
            evenement.save(update_fields=["resultat"])
            return Response({"statut": "transaction_inconnue"})
        resultat = synchroniser_transaction(transaction_paiement.id).statut
        evenement.traite_le = timezone.now()
        evenement.resultat = resultat
        evenement.save(update_fields=["traite_le", "resultat"])
        return Response({"statut": resultat})
