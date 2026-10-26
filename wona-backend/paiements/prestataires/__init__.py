from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from .base import NotificationInvalide, PrestatairePaiement, ResultatPrestataire
from .simule import PrestataireSimule


PRESTATAIRES = {PrestataireSimule.nom: PrestataireSimule}

__all__ = [
    "NotificationInvalide",
    "PrestatairePaiement",
    "ResultatPrestataire",
    "obtenir_prestataire",
]


def obtenir_prestataire(nom=None):
    nom = nom or settings.PAIEMENT_PRESTATAIRE
    try:
        return PRESTATAIRES[nom]()
    except KeyError as exc:
        raise ImproperlyConfigured(f"Prestataire de paiement inconnu : {nom}") from exc
