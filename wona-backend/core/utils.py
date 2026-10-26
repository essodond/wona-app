import ipaddress

from django.conf import settings
from django.db import transaction

from .models import JournalAudit, Notification
from .push import envoyer_notification_push


def adresse_ip(request):
    """Adresse du client, lue comme le fait le throttling DRF.

    Seule l'entrée ajoutée par le dernier proxy de confiance est retenue : les
    valeurs placées plus à gauche dans X-Forwarded-For sont fournies par le
    client et ne sont pas fiables.
    """

    adresse = request.META.get("REMOTE_ADDR")
    nombre_proxys = getattr(settings, "NUM_PROXIES", 0)
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if nombre_proxys > 0 and forwarded:
        adresses = [valeur.strip() for valeur in forwarded.split(",")]
        adresse = adresses[-min(nombre_proxys, len(adresses))]
    try:
        return str(ipaddress.ip_address(adresse))
    except (TypeError, ValueError):
        return None


def journaliser(request, action, cible=None, details=None):
    return JournalAudit.objects.create(
        utilisateur=request.user if request.user.is_authenticated else None,
        action=action,
        cible_type=cible.__class__.__name__ if cible else "",
        cible_id=str(getattr(cible, "pk", "")) if cible else "",
        details=details or {},
        adresse_ip=adresse_ip(request),
    )


def notifier(utilisateur, titre, message, type_notification="systeme", donnees=None):
    notification = Notification.objects.create(
        utilisateur=utilisateur,
        titre=titre,
        message=message,
        type=type_notification,
        donnees=donnees or {},
    )
    transaction.on_commit(lambda: envoyer_notification_push(notification))
    return notification
