"""Prestataire simulé pour le développement, les tests et un pilote fermé.

Il ne déplace aucun argent. Hors debug, il n'est accepté que si
``PAIEMENT_SIMULE_AUTORISE`` est explicitement activé, avec un secret propre
et sans confirmation automatique.
"""

import hashlib
import hmac
import json

from django.conf import settings

from .base import NotificationInvalide, PrestatairePaiement, ResultatPrestataire


class PrestataireSimule(PrestatairePaiement):
    nom = "simule"
    # Réservé aux tests : résultats imposés aux prochaines opérations.
    _prochains_resultats = []

    @staticmethod
    def _operations():
        from paiements.models import OperationSimulee

        return OperationSimulee.objects

    @classmethod
    def reinitialiser(cls):
        cls._prochains_resultats = []
        cls._operations().all().delete()

    @classmethod
    def definir_etat(cls, reference, statut, montant=None):
        """Simule une décision du prestataire (tests, ou admin en pilote)."""

        valeurs = {"statut": statut}
        if montant is not None:
            valeurs["montant"] = montant
        cls._operations().filter(reference=reference).update(**valeurs)

    @classmethod
    def forcer_prochain_resultat(cls, statut):
        cls._prochains_resultats.append(statut)

    def _ouvrir(self, transaction, statut_defaut):
        reference = f"SIM-{transaction.id.hex}"
        statut = (
            self._prochains_resultats.pop(0)
            if self._prochains_resultats
            else statut_defaut
        )
        self._operations().update_or_create(
            reference_marchand=str(transaction.id),
            defaults={
                "reference": reference,
                "statut": statut,
                "montant": transaction.montant,
                "devise": transaction.devise,
            },
        )
        return ResultatPrestataire(
            statut="echouee" if statut == "echouee" else "en_attente",
            reference=reference,
            message="Refusé par le prestataire simulé." if statut == "echouee" else "",
        )

    def initier_paiement(self, transaction):
        defaut = (
            "confirmee" if settings.PAIEMENT_SIMULE_AUTO_CONFIRMER else "en_attente"
        )
        return self._ouvrir(transaction, defaut)

    def verser(self, transaction):
        return self._ouvrir(transaction, "confirmee")

    def rembourser(self, transaction):
        return self._ouvrir(transaction, "confirmee")

    def verifier(self, transaction):
        operation = self._operations().filter(
            reference_marchand=str(transaction.id)
        ).first()
        if operation is None:
            return ResultatPrestataire(statut="inconnue")
        return ResultatPrestataire(
            statut=operation.statut,
            reference=operation.reference,
            montant=operation.montant,
            devise=operation.devise,
        )

    @staticmethod
    def signer(corps):
        return hmac.new(
            settings.PAIEMENT_SIMULE_SECRET.encode(), corps, hashlib.sha256
        ).hexdigest()

    def lire_notification(self, request):
        signature = request.headers.get("X-Wona-Signature", "")
        attendue = self.signer(request.body)
        if not signature or not hmac.compare_digest(signature, attendue):
            raise NotificationInvalide("Signature absente ou invalide.")
        try:
            donnees = json.loads(request.body)
            return {
                "identifiant_evenement": str(donnees["evenement"])[:120],
                "reference": str(donnees["reference"])[:120],
                "charge_utile": donnees,
            }
        except (ValueError, KeyError, TypeError) as exc:
            raise NotificationInvalide("Notification mal formée.") from exc
