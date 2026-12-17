from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core.places import PlaceAutocompleteView, PlaceDetailsView
from core.views import HealthView


api_patterns = [
    path("health/", HealthView.as_view(), name="health"),
    path(
        "localisation/autocomplete/",
        PlaceAutocompleteView.as_view(),
        name="place-autocomplete",
    ),
    path(
        "localisation/details/",
        PlaceDetailsView.as_view(),
        name="place-details",
    ),
    path("auth/", include("accounts.urls")),
    path("vendeurs/", include("vendeurs.urls")),
    path("livreurs/", include("livreurs.urls")),
    path("courses/", include("courses.urls")),
    path("administration/", include("core.urls")),
    path("paiements/", include("paiements.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    # Version explicite de l'API pour les clients récents ; « /api/ » reste
    # accepté pour les versions de l'application déjà installées. Les deux
    # préfixes pointent vers les mêmes vues.
    path("api/v1/", include(api_patterns)),
    path("api/", include(api_patterns)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
