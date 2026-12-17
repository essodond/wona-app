from datetime import timedelta

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Utilisateur
from courses.models import Course, HistoriqueStatut
from courses.services import (
    expirer_courses_en_attente,
    liberer_courses_sans_arrivee,
)


class DelaisEtRepublicationTests(APITestCase):
    def setUp(self):
        self.vendeur_user = Utilisateur.objects.create_user(
            telephone="95111111",
            role="vendeur",
            nom_complet="Boutique",
            telephone_verifie=True,
        )
        self.livreur_user = Utilisateur.objects.create_user(
            telephone="95222222",
            role="livreur",
            nom_complet="Kossi",
            telephone_verifie=True,
        )
        self.autre_livreur_user = Utilisateur.objects.create_user(
            telephone="95333333",
            role="livreur",
            nom_complet="Ama",
            telephone_verifie=True,
        )
        self.livreur_hors_ligne = Utilisateur.objects.create_user(
            telephone="95444444",
            role="livreur",
            nom_complet="Yao",
            telephone_verifie=True,
        )
        self.livreur_non_valide = Utilisateur.objects.create_user(
            telephone="95555555",
            role="livreur",
            nom_complet="Nouveau",
            telephone_verifie=True,
        )
        for user in (self.livreur_user, self.autre_livreur_user):
            user.livreur.statut_verification = "valide"
            user.livreur.statut_disponibilite = "disponible"
            user.livreur.save()
        self.livreur_hors_ligne.livreur.statut_verification = "valide"
        self.livreur_hors_ligne.livreur.statut_disponibilite = "hors_ligne"
        self.livreur_hors_ligne.livreur.save()

    def creer_course(
        self,
        statut="en_attente",
        livreur=None,
        publiee_le=None,
        acceptee_le=None,
    ):
        course = Course.objects.create(
            vendeur=self.vendeur_user.vendeur,
            livreur=livreur,
            destinataire_nom="Adjo",
            destinataire_telephone="+22890444444",
            adresse_depart="Tokoin, rue 12",
            zone_depart="Tokoin",
            adresse_arrivee="Bè, avenue du marché",
            zone_arrivee="Bè",
            description_colis="Vêtements",
            prix_livraison=1200,
            montant_a_recuperer=8500,
            statut=statut,
            publiee_le=publiee_le,
            acceptee_le=acceptee_le,
        )
        course.definir_pin("4821")
        course.save(update_fields=["code_pin_hash", "code_pin_apercu"])
        return course

    def test_publication_notifie_les_livreurs_disponibles(self):
        self.client.force_authenticate(self.vendeur_user)
        reponse = self.client.post(
            "/api/courses/",
            {
                "destinataire_nom": "Adjo",
                "destinataire_telephone": "90444444",
                "adresse_depart": "Tokoin, Lomé",
                "adresse_arrivee": "Bè, Lomé",
                "description_colis": "Colis",
                "prix_livraison": 1200,
                "montant_a_recuperer": 0,
                "publier": True,
            },
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        for user in (self.livreur_user, self.autre_livreur_user):
            self.assertTrue(
                user.notifications.filter(
                    titre="Nouvelle livraison disponible"
                ).exists()
            )
        self.assertFalse(
            self.livreur_hors_ligne.notifications.filter(
                titre="Nouvelle livraison disponible"
            ).exists()
        )
        self.assertFalse(
            self.livreur_non_valide.notifications.exists()
        )

    @override_settings(DELAI_EXPIRATION_COURSE_MIN=60)
    def test_demande_sans_livreur_expiree_passe_ordinateur(self):
        maintenant = timezone.now()
        ancienne = self.creer_course(
            publiee_le=maintenant - timedelta(minutes=61)
        )
        recente = self.creer_course(publiee_le=maintenant - timedelta(minutes=10))

        expirees = expirer_courses_en_attente()

        self.assertEqual(expirees, 1)
        ancienne.refresh_from_db()
        self.assertEqual(ancienne.statut, "annulee_vendeur")
        self.assertIn("Expirée", ancienne.motif_annulation)
        self.assertTrue(
            HistoriqueStatut.objects.filter(
                course=ancienne, nouveau_statut="annulee_vendeur"
            ).exists()
        )
        self.assertTrue(
            self.vendeur_user.notifications.filter(titre="Demande expirée").exists()
        )
        recente.refresh_from_db()
        self.assertEqual(recente.statut, "en_attente")

    @override_settings(DELAI_ARRIVEE_RETRAIT_MIN=45)
    def test_livreur_non_arrive_au_retrait_rend_la_course(self):
        maintenant = timezone.now()
        livreur = self.livreur_user.livreur
        livreur.statut_disponibilite = "en_livraison"
        livreur.save()
        course = self.creer_course(
            statut="acceptee",
            livreur=livreur,
            acceptee_le=maintenant - timedelta(minutes=46),
            publiee_le=maintenant - timedelta(minutes=50),
        )

        liberees = liberer_courses_sans_arrivee()

        self.assertEqual(liberees, 1)
        course.refresh_from_db()
        self.assertEqual(course.statut, "en_attente")
        self.assertIsNone(course.livreur)
        self.assertIsNone(course.acceptee_le)
        self.assertFalse(course.remise_confirmee_par_vendeur)
        self.assertIsNotNone(course.publiee_le)
        livreur.refresh_from_db()
        self.assertEqual(livreur.statut_disponibilite, "disponible")
        self.assertTrue(
            self.vendeur_user.notifications.filter(
                titre="Recherche d'un nouveau livreur"
            ).exists()
        )
        self.assertTrue(
            self.livreur_user.notifications.filter(titre="Course retirée").exists()
        )
        self.assertTrue(
            self.autre_livreur_user.notifications.filter(
                titre="Nouvelle livraison disponible"
            ).exists()
        )

    @override_settings(DELAI_ARRIVEE_RETRAIT_MIN=45)
    def test_livreur_arrive_dans_les_delais_non_retire(self):
        maintenant = timezone.now()
        livreur = self.livreur_user.livreur
        livreur.statut_disponibilite = "en_livraison"
        livreur.save()
        course = self.creer_course(
            statut="en_route_retrait",
            livreur=livreur,
            acceptee_le=maintenant - timedelta(minutes=10),
            publiee_le=maintenant - timedelta(minutes=15),
        )
        self.assertEqual(liberer_courses_sans_arrivee(), 0)
        course.refresh_from_db()
        self.assertEqual(course.statut, "en_route_retrait")

    def test_desistement_du_livreur_republie_la_course(self):
        livreur = self.livreur_user.livreur
        livreur.statut_disponibilite = "en_livraison"
        livreur.save()
        course = self.creer_course(
            statut="acceptee",
            livreur=livreur,
            acceptee_le=timezone.now(),
            publiee_le=timezone.now(),
        )
        self.client.force_authenticate(self.livreur_user)

        reponse = self.client.post(
            f"/api/courses/{course.id}/annuler/",
            {"motif": "Moto en panne"},
            format="json",
        )

        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["statut"], "en_attente")
        self.assertIsNone(reponse.data["livreur"])
        course.refresh_from_db()
        self.assertEqual(course.statut, "en_attente")
        self.assertIsNone(course.livreur)
        self.assertIsNone(course.acceptee_le)
        self.assertEqual(
            course.historique_statuts.order_by("-date_creation").first().nouveau_statut,
            "en_attente",
        )
        livreur.refresh_from_db()
        self.assertEqual(livreur.statut_disponibilite, "disponible")
        self.assertTrue(
            self.vendeur_user.notifications.filter(
                titre="Votre demande est de nouveau publiée"
            ).exists()
        )
        self.assertTrue(
            self.autre_livreur_user.notifications.filter(
                titre="Nouvelle livraison disponible"
            ).exists()
        )

    def test_desistement_du_livreur_apres_paiement_sans_remboursement(self):
        livreur = self.livreur_user.livreur
        livreur.statut_disponibilite = "en_livraison"
        livreur.save()
        course = self.creer_course(
            statut="acceptee",
            livreur=livreur,
            acceptee_le=timezone.now(),
            publiee_le=timezone.now(),
        )
        course.paiement_confirme_le = timezone.now()
        course.save(update_fields=["paiement_confirme_le"])
        self.client.force_authenticate(self.livreur_user)

        reponse = self.client.post(
            f"/api/courses/{course.id}/annuler/",
            {"motif": "Problème personnel"},
            format="json",
        )

        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["statut"], "en_attente")
        self.assertFalse(
            course.transactions.filter(type="remboursement_vendeur").exists()
        )

    @override_settings(
        DELAI_EXPIRATION_COURSE_MIN=60, DELAI_ARRIVEE_RETRAIT_MIN=45
    )
    def test_commande_traiter_echeances(self):
        from io import StringIO

        maintenant = timezone.now()
        self.creer_course(publiee_le=maintenant - timedelta(minutes=61))
        livreur = self.livreur_user.livreur
        livreur.statut_disponibilite = "en_livraison"
        livreur.save()
        self.creer_course(
            statut="acceptee",
            livreur=livreur,
            acceptee_le=maintenant - timedelta(minutes=46),
            publiee_le=maintenant - timedelta(minutes=50),
        )
        sortie = StringIO()
        call_command("traiter_echeances", stdout=sortie)
        self.assertIn("1 demande(s) expirée(s)", sortie.getvalue())
        self.assertIn("1 course(s) remise(s)", sortie.getvalue())
