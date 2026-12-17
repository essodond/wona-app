import json
import logging
from datetime import timedelta
from urllib import error, request

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import Notification, TicketPush


logger = logging.getLogger(__name__)
TAILLE_LOT = 100
TAILLE_LOT_RECUS = 1000


def _entetes():
    entetes = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Accept-Encoding": "gzip, deflate",
    }
    if settings.EXPO_ACCESS_TOKEN:
        entetes["Authorization"] = f"Bearer {settings.EXPO_ACCESS_TOKEN}"
    return entetes


def _poster_api(url, donnees):
    requete = request.Request(
        url,
        data=json.dumps(donnees).encode("utf-8"),
        headers=_entetes(),
        method="POST",
    )
    try:
        with request.urlopen(requete, timeout=8) as reponse:
            if not 200 <= reponse.status < 300:
                logger.warning("Expo Push a répondu avec le statut %s.", reponse.status)
                return None
            corps = reponse.read()
    except (error.HTTPError, error.URLError, TimeoutError, OSError):
        logger.exception("Échec d'appel à Expo Push (%s).", url)
        return None
    if not corps:
        return None
    try:
        return json.loads(corps.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        logger.warning("Réponse Expo Push illisible.")
        return None


def _desactiver_appareil(appareil):
    if appareil.actif:
        appareil.__class__.objects.filter(pk=appareil.pk).update(actif=False)
        appareil.actif = False
        return True
    return False


def envoyer_notification_push(notification):
    if not settings.EXPO_PUSH_ENABLED:
        return
    appareils = list(
        notification.utilisateur.appareils_notification.filter(actif=True)
    )
    if not appareils:
        return
    for debut in range(0, len(appareils), TAILLE_LOT):
        lot = appareils[debut : debut + TAILLE_LOT]
        messages = [
            {
                "to": appareil.jeton,
                "title": notification.titre,
                "body": notification.message,
                "data": notification.donnees,
                "sound": "default",
                "channelId": "wona",
            }
            for appareil in lot
        ]
        reponse = _poster_api(settings.EXPO_PUSH_URL, messages)
        if not isinstance(reponse, dict):
            continue
        tickets = reponse.get("data")
        if not isinstance(tickets, list):
            continue
        for appareil, ticket in zip(lot, tickets):
            if not isinstance(ticket, dict):
                continue
            if ticket.get("status") == "ok" and ticket.get("id"):
                TicketPush.objects.get_or_create(
                    ticket_id=str(ticket["id"]),
                    defaults={
                        "appareil": appareil,
                        "notification": notification,
                    },
                )
            elif ticket.get("status") == "error":
                details = ticket.get("details")
                erreur = str(
                    (details.get("error") if isinstance(details, dict) else None)
                    or ticket.get("message")
                    or "Erreur push"
                )
                logger.warning(
                    "Ticket push refusé pour l'appareil %s : %s",
                    appareil.pk,
                    erreur,
                )
                if erreur == "DeviceNotRegistered":
                    _desactiver_appareil(appareil)


def envoyer_notification_push_par_id(notification_id):
    notification = Notification.objects.filter(pk=notification_id).first()
    if notification is not None:
        envoyer_notification_push(notification)


def traiter_recus_push():
    """Lit les accusés de réception Expo et désactive les jetons morts."""

    statistiques = {"traites": 0, "jetons_desactives": 0}
    maintenant = timezone.now()
    tickets = list(
        TicketPush.objects.filter(traite_le__isnull=True)
        .select_related("appareil")
        .order_by("cree_le", "pk")[:TAILLE_LOT_RECUS]
    )
    if not tickets:
        return statistiques
    limite_expiration = maintenant - timedelta(hours=24)

    with transaction.atomic():
        for debut in range(0, len(tickets), TAILLE_LOT_RECUS):
            lot = tickets[debut : debut + TAILLE_LOT_RECUS]
            reponse = _poster_api(
                settings.EXPO_PUSH_RECEIPTS_URL,
                {"ids": [ticket.ticket_id for ticket in lot]},
            )
            if not isinstance(reponse, dict):
                continue
            recus = reponse.get("data")
            if not isinstance(recus, dict):
                continue
            for ticket in lot:
                recu = recus.get(ticket.ticket_id)
                if not isinstance(recu, dict):
                    if ticket.cree_le < limite_expiration:
                        ticket.statut = "expire"
                        ticket.erreur = "Accusé de réception introuvable après 24 h."
                        ticket.traite_le = maintenant
                        ticket.save(update_fields=["statut", "erreur", "traite_le"])
                        statistiques["traites"] += 1
                    continue
                ticket.traite_le = maintenant
                if recu.get("status") == "ok":
                    ticket.statut = "ok"
                    ticket.save(update_fields=["statut", "traite_le"])
                else:
                    details = recu.get("details")
                    erreur = str(
                        (details.get("error") if isinstance(details, dict) else None)
                        or recu.get("message")
                        or "Erreur push"
                    )
                    ticket.statut = "erreur"
                    ticket.erreur = erreur[:160]
                    ticket.save(update_fields=["statut", "erreur", "traite_le"])
                    if erreur == "DeviceNotRegistered":
                        if _desactiver_appareil(ticket.appareil):
                            statistiques["jetons_desactives"] += 1
                statistiques["traites"] += 1
    return statistiques
