"""Paiements Mobile Money passant par Wona (décision D-01).

Wona ne tient aucun portefeuille : le vendeur paie la course via le
prestataire, Wona conserve sa commission et reverse le solde au livreur.
Chaque mouvement est tracé par une transaction (état côté prestataire) et
par des écritures comptables qui ne sont jamais modifiées ni supprimées.
"""

import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


OPERATEURS = [("mixx", "Mixx by Yas"), ("flooz", "Flooz")]


class TransactionPaiement(models.Model):
    TYPES = [
        ("paiement_vendeur", "Paiement de la course par le vendeur"),
        ("versement_livreur", "Versement au livreur"),
        ("remboursement_vendeur", "Remboursement au vendeur"),
    ]
    STATUTS = [
        ("initiee", "Initiée"),
        ("en_attente", "En attente de confirmation"),
        ("confirmee", "Confirmée"),
        ("echouee", "Échouée"),
        ("annulee", "Annulée"),
    ]
    EN_COURS = {"initiee", "en_attente"}
    TERMINAUX = {"confirmee", "echouee", "annulee"}

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(
        "courses.Course", on_delete=models.PROTECT, related_name="transactions"
    )
    type = models.CharField(max_length=30, choices=TYPES)
    statut = models.CharField(max_length=20, choices=STATUTS, default="initiee")
    # Montant déplacé chez le prestataire, en FCFA entiers. Pour un paiement
    # du vendeur, il inclut les frais refacturés (champ « frais »).
    montant = models.BigIntegerField(validators=[MinValueValidator(1)])
    frais = models.BigIntegerField(default=0, validators=[MinValueValidator(0)])
    devise = models.CharField(max_length=3, default="XOF")
    operateur = models.CharField(max_length=10, choices=OPERATEURS)
    numero = models.CharField(max_length=20)
    prestataire = models.CharField(max_length=30)
    reference_prestataire = models.CharField(
        max_length=120, null=True, blank=True, unique=True
    )
    cle_idempotence = models.CharField(max_length=80, unique=True)
    initiee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions_initiees",
    )
    message = models.CharField(max_length=255, blank=True)
    cree_le = models.DateTimeField(auto_now_add=True)
    modifie_le = models.DateTimeField(auto_now=True)
    confirmee_le = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-cree_le"]
        indexes = [models.Index(fields=["course", "type", "statut"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(montant__gt=0), name="transaction_montant_positif"
            ),
            # Pas de double paiement : une seule opération en cours et une
            # seule confirmée par course et par type.
            models.UniqueConstraint(
                fields=["course", "type"],
                condition=Q(statut__in=["initiee", "en_attente"]),
                name="transaction_unique_en_cours",
            ),
            models.UniqueConstraint(
                fields=["course", "type"],
                condition=Q(statut="confirmee"),
                name="transaction_unique_confirmee",
            ),
        ]

    def __str__(self):
        return f"{self.get_type_display()} {self.montant} FCFA ({self.statut})"


class EcrituresQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise PermissionError("Les écritures comptables sont immuables.")

    def delete(self):
        raise PermissionError("Les écritures comptables sont immuables.")


class EcritureComptable(models.Model):
    """Grand livre en partie double, en écriture seule."""

    COMPTES = [
        ("tresorerie", "Trésorerie (compte marchand chez le prestataire)"),
        ("fonds_courses", "Fonds des courses en attente de reversement"),
        ("commission_wona", "Commissions Wona"),
        ("frais_prestataire", "Frais du prestataire"),
    ]
    SENS = [("debit", "Débit"), ("credit", "Crédit")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transaction = models.ForeignKey(
        TransactionPaiement, on_delete=models.PROTECT, related_name="ecritures"
    )
    course = models.ForeignKey(
        "courses.Course", on_delete=models.PROTECT, related_name="ecritures"
    )
    compte = models.CharField(max_length=30, choices=COMPTES)
    sens = models.CharField(max_length=6, choices=SENS)
    montant = models.BigIntegerField(validators=[MinValueValidator(1)])
    libelle = models.CharField(max_length=200)
    cree_le = models.DateTimeField(auto_now_add=True)

    objects = EcrituresQuerySet.as_manager()

    class Meta:
        ordering = ["cree_le"]
        indexes = [models.Index(fields=["course", "compte"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(montant__gt=0), name="ecriture_montant_positif"
            )
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("Les écritures comptables sont immuables.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("Les écritures comptables sont immuables.")


class EvenementWebhook(models.Model):
    """Notification brute reçue d'un prestataire, conservée telle quelle."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    prestataire = models.CharField(max_length=30)
    identifiant_evenement = models.CharField(max_length=120, blank=True)
    signature_valide = models.BooleanField(default=False)
    charge_utile = models.JSONField(default=dict)
    adresse_ip = models.GenericIPAddressField(null=True, blank=True)
    recu_le = models.DateTimeField(auto_now_add=True)
    traite_le = models.DateTimeField(null=True, blank=True)
    resultat = models.CharField(max_length=60, blank=True)

    class Meta:
        ordering = ["-recu_le"]
        constraints = [
            # Seules les notifications authentifiées réservent un identifiant :
            # un faux message ne peut pas bloquer un vrai événement.
            models.UniqueConstraint(
                fields=["prestataire", "identifiant_evenement"],
                condition=Q(signature_valide=True),
                name="evenement_webhook_unique",
            )
        ]


class OperationSimulee(models.Model):
    """État tenu « chez le prestataire » simulé (aucun argent réel).

    Stocké en base pour être partagé entre les workers gunicorn.
    """

    reference_marchand = models.CharField(max_length=64, unique=True)
    reference = models.CharField(max_length=80, unique=True)
    statut = models.CharField(max_length=20)
    montant = models.BigIntegerField()
    devise = models.CharField(max_length=3, default="XOF")
    modifie_le = models.DateTimeField(auto_now=True)
