from django.urls import path

from .views import NotificationPrestataireView


urlpatterns = [
    path(
        "notifications/<slug:prestataire>/",
        NotificationPrestataireView.as_view(),
        name="paiement-notification",
    ),
]
