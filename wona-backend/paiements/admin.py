from django.contrib import admin

from .models import EcritureComptable, EvenementWebhook, TransactionPaiement


class LectureSeuleAdmin(admin.ModelAdmin):
    """Les traces financières ne se modifient jamais depuis l'admin Django."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TransactionPaiement)
class TransactionPaiementAdmin(LectureSeuleAdmin):
    list_display = ["course", "type", "statut", "montant", "operateur", "cree_le"]
    list_filter = ["type", "statut", "prestataire"]
    search_fields = ["course__reference", "reference_prestataire"]


@admin.register(EcritureComptable)
class EcritureComptableAdmin(LectureSeuleAdmin):
    list_display = ["course", "compte", "sens", "montant", "cree_le"]
    list_filter = ["compte", "sens"]


@admin.register(EvenementWebhook)
class EvenementWebhookAdmin(LectureSeuleAdmin):
    list_display = ["prestataire", "identifiant_evenement", "signature_valide", "resultat", "recu_le"]
    list_filter = ["prestataire", "signature_valide"]
