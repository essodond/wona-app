import shutil
import tempfile
import uuid

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Utilisateur
from core.outils_tests import photo_png

from .models import Course, Signalement
from .services import creer_paiements


MEDIA_TEMPORAIRE = tempfile.mkdtemp(prefix="wona-tests-")


@override_settings(MEDIA_ROOT=MEDIA_TEMPORAIRE)
class SecuriteCoursesTests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMPORAIRE, ignore_errors=True)

    def setUp(self):
        cache.clear()
        self.vendeur_user = Utilisateur.objects.create_user(
            telephone="91111111", role="vendeur", nom_complet="Boutique"
        )
        self.livreur_user = Utilisateur.objects.create_user(
            telephone="91222222", role="livreur", nom_complet="Kossi"
        )
        self.autre_livreur_user = Utilisateur.objects.create_user(
            telephone="91333333", role="livreur", nom_complet="Ama"
        )
        self.livreur_non_valide = Utilisateur.objects.create_user(
            telephone="91444444", role="livreur", nom_complet="Nouveau"
        )
        for user in [self.livreur_user, self.autre_livreur_user]:
            user.livreur.statut_verification = "valide"
            user.livreur.statut_disponibilite = "disponible"
            user.livreur.save()
        self.course = self.creer_course()

    def creer_course(self, statut="en_attente", livreur=None):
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
        )
        course.definir_pin("4821")
        course.save(update_fields=["code_pin_hash", "code_pin_apercu"])
        creer_paiements(course)
        return course

    def course_en_livraison(self):
        livreur = self.livreur_user.livreur
        livreur.statut_disponibilite = "en_livraison"
        livreur.save()
        return self.creer_course(statut="en_livraison", livreur=livreur)

    def confirmer(self, course, pin):
        self.client.force_authenticate(self.livreur_user)
        return self.client.post(
            f"/api/courses/{course.id}/confirmer_livraison/",
            {"pin": pin, "preuve": photo_png()},
            format="multipart",
        )

    # PIN de livraison ---------------------------------------------------

    def test_pin_faux_compte_et_bloque_apres_cinq_essais(self):
        course = self.course_en_livraison()
        for essai in range(1, 5):
            reponse = self.confirmer(course, "0000")
            self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
            course.refresh_from_db()
            self.assertEqual(course.pin_echecs, essai)
            self.assertEqual(course.statut, "en_livraison")

        cinquieme = self.confirmer(course, "0000")
        self.assertEqual(cinquieme.status_code, status.HTTP_400_BAD_REQUEST)
        course.refresh_from_db()
        self.assertEqual(course.statut, "litige")
        self.livreur_user.livreur.refresh_from_db()
        self.assertEqual(self.livreur_user.livreur.statut_disponibilite, "disponible")
        self.assertTrue(
            self.vendeur_user.notifications.filter(titre="Livraison bloquée").exists()
        )

        cache.clear()
        bon_pin = self.confirmer(course, "4821")
        self.assertEqual(bon_pin.status_code, status.HTTP_400_BAD_REQUEST)
        course.refresh_from_db()
        self.assertEqual(course.statut, "litige")

    def test_bon_pin_apres_erreurs_termine_la_livraison(self):
        course = self.course_en_livraison()
        self.confirmer(course, "0000")
        reponse = self.confirmer(course, "4821")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        course.refresh_from_db()
        self.assertEqual(course.statut, "livree")
        self.livreur_user.livreur.refresh_from_db()
        self.assertEqual(self.livreur_user.livreur.statut_disponibilite, "disponible")

    def test_hachage_pin_absent_du_portail_admin(self):
        admin = Utilisateur.objects.create_superuser(
            telephone="91999999", password="MotDePasseAdmin-Tres-Solide-2026", role="admin"
        )
        self.client.force_authenticate(admin)
        reponse = self.client.get(f"/api/administration/courses/{self.course.id}/")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertNotIn("code_pin_hash", reponse.data)
        self.assertIn("reference", reponse.data)

    # Visibilité ---------------------------------------------------------

    def test_livreur_non_valide_ne_voit_pas_les_demandes(self):
        self.client.force_authenticate(self.livreur_non_valide)
        liste = self.client.get("/api/courses/")
        self.assertEqual(liste.status_code, status.HTTP_200_OK)
        self.assertEqual(liste.data["count"], 0)
        detail = self.client.get(f"/api/courses/{self.course.id}/")
        self.assertEqual(detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_paiements_et_historique_masques_avant_acceptation(self):
        self.client.force_authenticate(self.autre_livreur_user)
        reponse = self.client.get(f"/api/courses/{self.course.id}/")
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["paiements"], [])
        self.assertEqual(reponse.data["historique_statuts"], [])
        self.assertIsNone(reponse.data["montant_a_recuperer"])

        self.client.force_authenticate(self.vendeur_user)
        vendeur = self.client.get(f"/api/courses/{self.course.id}/")
        self.assertEqual(len(vendeur.data["paiements"]), 3)

    def test_fiche_livreur_sans_documents_ni_position_apres_course(self):
        livreur = self.livreur_user.livreur
        livreur.derniere_position_lat = "6.130000"
        livreur.derniere_position_lng = "1.220000"
        livreur.save()
        course = self.course_en_livraison()
        self.client.force_authenticate(self.vendeur_user)

        pendant = self.client.get(f"/api/courses/{course.id}/").data["livreur_detail"]
        self.assertNotIn("documents", pendant)
        self.assertEqual(pendant["derniere_position_lat"], "6.130000")

        course.statut = "livree"
        course.save()
        apres = self.client.get(f"/api/courses/{course.id}/").data["livreur_detail"]
        self.assertIsNone(apres["derniere_position_lat"])
        self.assertIsNone(apres["derniere_position_lng"])

    # Signalements -------------------------------------------------------

    def test_non_participant_ne_peut_pas_signaler(self):
        self.client.force_authenticate(self.autre_livreur_user)
        url = f"/api/courses/{self.course.id}/signalements/"
        creation = self.client.post(
            url, {"motif": "autre", "description": "Spam"}, format="json"
        )
        self.assertEqual(creation.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Signalement.objects.exists())
        lecture = self.client.get(url)
        self.assertEqual(lecture.status_code, status.HTTP_403_FORBIDDEN)

    def test_signalement_vendeur_passe_en_litige_et_libere_le_livreur(self):
        course = self.course_en_livraison()
        self.client.force_authenticate(self.vendeur_user)
        reponse = self.client.post(
            f"/api/courses/{course.id}/signalements/",
            {"motif": "colis", "description": "Colis abîmé"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        course.refresh_from_db()
        self.assertEqual(course.statut, "litige")
        self.livreur_user.livreur.refresh_from_db()
        self.assertEqual(self.livreur_user.livreur.statut_disponibilite, "disponible")

    def test_preuve_de_signalement_au_contenu_falsifie_refusee(self):
        self.client.force_authenticate(self.vendeur_user)
        faux_pdf = SimpleUploadedFile(
            "preuve.pdf", b"<html><script>alert(1)</script></html>", "application/pdf"
        )
        reponse = self.client.post(
            f"/api/courses/{self.course.id}/signalements/",
            {"motif": "autre", "description": "Test", "preuve": faux_pdf},
            format="multipart",
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Signalement.objects.exists())

    def test_preuve_valide_renommee_aleatoirement(self):
        self.client.force_authenticate(self.vendeur_user)
        pdf = SimpleUploadedFile(
            "cni-adjo-90444444.pdf", b"%PDF-1.4\n%fin", "application/pdf"
        )
        reponse = self.client.post(
            f"/api/courses/{self.course.id}/signalements/",
            {"motif": "autre", "description": "Test", "preuve": pdf},
            format="multipart",
        )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        nom = Signalement.objects.get().preuve.name
        self.assertTrue(nom.startswith("courses/signalements/"))
        self.assertNotIn("90444444", nom)

    # Disponibilité et erreurs -------------------------------------------

    def test_annulation_par_le_livreur_le_libere(self):
        livreur = self.livreur_user.livreur
        livreur.statut_disponibilite = "en_livraison"
        livreur.save()
        course = self.creer_course(statut="acceptee", livreur=livreur)
        self.client.force_authenticate(self.livreur_user)
        reponse = self.client.post(
            f"/api/courses/{course.id}/annuler/",
            {"motif": "Moto en panne"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        livreur.refresh_from_db()
        self.assertEqual(livreur.statut_disponibilite, "disponible")

    def test_course_inconnue_renvoie_404(self):
        self.client.force_authenticate(self.vendeur_user)
        reponse = self.client.post(f"/api/courses/{uuid.uuid4()}/confirmer_remise/")
        self.assertEqual(reponse.status_code, status.HTTP_404_NOT_FOUND)

    def test_prix_min_invalide_renvoie_400(self):
        self.client.force_authenticate(self.livreur_user)
        reponse = self.client.get("/api/courses/disponibles/?prix_min=abc")
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
