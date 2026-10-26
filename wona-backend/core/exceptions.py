import logging

from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.views import exception_handler


logger = logging.getLogger(__name__)


def api_exception_handler(exc, context):
    # Ressource inconnue : 404 ; donnée refusée par Django (UUID mal formé…) :
    # 400. Dans les deux cas, plus d'erreur serveur 500.
    if isinstance(exc, ObjectDoesNotExist):
        # Tracé : un profil manquant (bogue) ne doit pas passer inaperçu.
        logger.warning("Objet introuvable : %s", exc)
        exc = NotFound()
    elif isinstance(exc, DjangoValidationError):
        exc = ValidationError(
            exc.message_dict if hasattr(exc, "error_dict") else exc.messages
        )
    response = exception_handler(exc, context)
    if response is None:
        return response

    response.data = {
        "erreur": {
            "code": getattr(exc, "default_code", "erreur"),
            "details": response.data,
        }
    }
    return response
