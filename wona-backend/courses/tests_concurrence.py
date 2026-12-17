"""Vérifie les verrous de lignes sous accès concurrent (PostgreSQL en CI)."""

import threading
import unittest
import uuid

from django.db import close_old_connections, connection
from django.test import TransactionTestCase, override_settings
from rest_framework import serializers

from accounts.models import Utilisateur
from courses.models import Course
from courses.services import accepter_course, creer_paiements
from paiements.services import Conflit, initier_paiement


class RequeteFactice:
    def __init__(self, utilisateur):
        self.user = utilisateur
        self.META = {}
        self.method = "POST"


def lancer_en_parallele(appels):
    barriere = threading.Barrier(len(appels))
    resultats = [None] * len(appels)

    def executer(index, appel):
        close_old_connections()
        try:
            barriere.wait(timeout=10)
            resultats[index] = ("ok", appel())
        except Exception as exc:  # noqa: BLE001 - le test inspecte l'erreur
            resultats[index] = ("erreur", exc)
        finally:
            close_old_connections()

    fils = [
        threading.Thread(target=executer, args=(index, appel))
        for index, appel in enumerate(appels)
    ]
    for fil in fils:
        fil.start()
    for fil in fils:
        fil.join(timeout=30)
    return resultats


@unittest.skipUnless(
    connection.vendor == "postgresql",
    "Les verrous de lignes SELECT FOR UPDATE exigent PostgreSQL.",
)
@override_settings(
    PAIEMENT_PRESTATAIRE="simule",
    PAIEMENT_SIMULE_AUTO_CONFIRMER=True,
    PAIEMENT_SIMULE_AUTORISE=True,
)
class ConcurrenceTests(TransactionTestCase):
    def setUp(self):
        self.vendeur_user = Utilisateur.objects.create_user(
            telephone="94111111",
            role="vendeur",
            nom_complet="Boutique",
            telephone_verifie=True,
        )
        self.livreurs = []
        for telephone, nom in (("94222222", "Kossi"), ("94333333", "Ama")):
            livreur_user = Utilisateur.objects.create_user(
                telephone=telephone,
                role="livreur",
                nom_complet=nom,
                telephone_verifie=True,
            )
            livreur_user.livreur.statut_verification = "valide"
            livreur_user.livreur.statut_disponibilite = "disponible"
            livreur_user.livreur.save()
            self.livreurs.append(livreur_user)
        self.course = Course.objects.create(
            vendeur=self.vendeur_user.vendeur,
            destinataire_nom="Adjo",
            destinataire_telephone="+22890444444",
            adresse_depart="Tokoin",
            zone_depart="Tokoin",
            adresse_arrivee="Bè",
            zone_arrivee="Bè",
            description_colis="Vêtements",
            prix_livraison=1200,
            montant_a_recuperer=8500,
            statut="en_attente",
        )
        creer_paiements(self.course)

    def test_deux_livreurs_ne_peuvent_pas_accepter_la_meme_course(self):
        resultats = lancer_en_parallele(
            [
                lambda user=user: accepter_course(
                    self.course.id, RequeteFactice(user)
                )
                for user in self.livreurs
            ]
        )
        succes = [resultat for resultat in resultats if resultat[0] == "ok"]
        erreurs = [resultat for resultat in resultats if resultat[0] == "erreur"]
        self.assertEqual(len(succes), 1, resultats)
        self.assertEqual(len(erreurs), 1, resultats)
        self.assertIsInstance(erreurs[0][1], serializers.ValidationError)
        self.course.refresh_from_db()
        self.assertEqual(self.course.statut, "acceptee")
        self.assertEqual(
            self.course.historique_statuts.filter(nouveau_statut="acceptee").count(),
            1,
        )

    def test_double_paiement_simultane_cree_une_seule_transaction(self):
        self.course.statut = "acceptee"
        self.course.livreur = self.livreurs[0].livreur
        self.course.save(update_fields=["statut", "livreur"])
        resultats = lancer_en_parallele(
            [
                lambda index=index: initier_paiement(
                    self.course.id,
                    self.vendeur_user,
                    "flooz",
                    "90111111",
                    f"cle-concurrente-{uuid.uuid4().hex}-{index}",
                )
                for index in range(2)
            ]
        )
        succes = [resultat for resultat in resultats if resultat[0] == "ok"]
        erreurs = [resultat for resultat in resultats if resultat[0] == "erreur"]
        self.assertEqual(len(succes), 1, resultats)
        self.assertEqual(len(erreurs), 1, resultats)
        self.assertIsInstance(erreurs[0][1], Conflit)
        self.course.refresh_from_db()
        self.assertIsNotNone(self.course.paiement_confirme_le)
        self.assertEqual(
            self.course.transactions.filter(type="paiement_vendeur").count(), 1
        )
