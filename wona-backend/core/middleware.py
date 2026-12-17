"""Intergiciels transverses de l'API."""

from django.conf import settings
from django.http import JsonResponse


class LimiteTailleRequeteMiddleware:
    """Refuse les requêtes dont le corps annoncé dépasse la limite permise."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        limite = getattr(settings, "LIMITE_REQUETE_OCTETS", 8 * 1024 * 1024)
        taille_annoncee = request.META.get("CONTENT_LENGTH")
        if taille_annoncee:
            try:
                taille = int(taille_annoncee)
            except ValueError:
                taille = 0
            if taille > limite:
                return JsonResponse(
                    {
                        "detail": (
                            "Requête trop volumineuse : "
                            f"{limite // (1024 * 1024)} Mo maximum."
                        )
                    },
                    status=413,
                )
        return self.get_response(request)
