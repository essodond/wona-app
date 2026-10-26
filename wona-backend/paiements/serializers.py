from rest_framework import serializers

from accounts.validators import normaliser_telephone

from .models import OPERATEURS, TransactionPaiement


def masquer_numero(numero):
    return f"••••••{numero[-2:]}" if numero else ""


class TransactionPaiementSerializer(serializers.ModelSerializer):
    type_label = serializers.CharField(source="get_type_display", read_only=True)
    statut_label = serializers.CharField(source="get_statut_display", read_only=True)
    numero = serializers.SerializerMethodField()

    class Meta:
        model = TransactionPaiement
        fields = [
            "id",
            "type",
            "type_label",
            "statut",
            "statut_label",
            "montant",
            "frais",
            "devise",
            "operateur",
            "numero",
            "reference_prestataire",
            "message",
            "cree_le",
            "confirmee_le",
        ]
        read_only_fields = fields

    def get_numero(self, obj):
        return masquer_numero(obj.numero)


class AdminTransactionPaiementSerializer(TransactionPaiementSerializer):
    reference_course = serializers.CharField(source="course.reference", read_only=True)

    class Meta(TransactionPaiementSerializer.Meta):
        fields = TransactionPaiementSerializer.Meta.fields + [
            "course",
            "reference_course",
            "prestataire",
            "cle_idempotence",
        ]
        read_only_fields = fields

    def get_numero(self, obj):
        return obj.numero


class DemandePaiementSerializer(serializers.Serializer):
    operateur = serializers.ChoiceField(choices=OPERATEURS)
    numero = serializers.CharField(max_length=30)
    cle_idempotence = serializers.RegexField(
        r"^[A-Za-z0-9_-]{8,64}$",
        help_text="Identifiant unique généré par l'application pour ce paiement.",
    )

    def validate_numero(self, value):
        return normaliser_telephone(value)
