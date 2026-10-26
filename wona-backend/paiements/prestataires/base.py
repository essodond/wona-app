import math
from dataclasses import dataclass

from django.conf import settings


@dataclass
class ResultatPrestataire:
    """Réponse normalisée d'un prestataire.

    ``statut`` vaut « en_attente », « confirmee », « echouee », « annulee » ou
    « inconnue » (opération jamais reçue par le prestataire).
    ``montant`` et ``devise`` sont ceux réellement constatés par le
    prestataire : une confirmation sans eux, ou différente du montant attendu,
    n'est jamais acceptée.
    """

    statut: str
    reference: str = ""
    montant: int | None = None
    devise: str | None = None
    message: str = ""


class NotificationInvalide(Exception):
    """Notification dont l'authenticité n'a pas pu être établie."""


class PrestatairePaiement:
    """Contrat commun aux prestataires Mobile Money (CinetPay, simulé…).

    Règles :
    - une confirmation n'est jamais déduite d'une notification ni du retour de
      l'application ; Wona la vérifie toujours avec ``verifier`` ;
    - chaque ordre est transmis avec sa référence marchand ``str(transaction.id)``
      et ``verifier`` retrouve l'opération par cette référence : un délai
      dépassé à l'envoi ne fait jamais perdre la trace d'un ordre exécuté.
    """

    nom = ""

    def calculer_frais(self, montant):
        """Frais refacturés au vendeur (décision du 26/10/2026)."""

        pourcentage = settings.PAIEMENT_FRAIS_POURCENTAGE
        return math.ceil(montant * pourcentage / 100) + settings.PAIEMENT_FRAIS_FIXE

    def initier_paiement(self, transaction):
        raise NotImplementedError

    def verifier(self, transaction):
        raise NotImplementedError

    def verser(self, transaction):
        raise NotImplementedError

    def rembourser(self, transaction):
        raise NotImplementedError

    def lire_notification(self, request):
        """Authentifie la notification et renvoie ``identifiant_evenement``,
        ``reference`` et la charge utile ; lève ``NotificationInvalide``."""

        raise NotImplementedError
