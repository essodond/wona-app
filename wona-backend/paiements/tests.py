import json
import shutil
import tempfile
from datetime import timedelta
from unittest import mock

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Utilisateur
from core.models import ParametresPlateforme
from core.outils_tests import photo_png
from courses.models import Course
from courses.services import creer_paiements

from .models import EcritureComptable, EvenementWebhook, TransactionPaiement
from .prestataires import ResultatPrestataire
from .prestataires.simule import PrestataireSimule
from .services import declencher_versement, solde_fonds_course


MEDIA_TEMPORAIRE = tempfile.mkdtemp(prefix="wona-tests-paiements-")
SECRET = "secret-de-test-des-notifications"


@override_settings(
    MEDIA_ROOT=MEDIA_TEMPORAIRE,
    PAIEMENT_PRESTATAIRE="simule",
    PAIEMENT_SIMULE_AUTO_CONFIRMER=False,
    PAIEMENT_SIMULE_SECRET=SECRET,
    PAIEMENT_FRAIS_POURCENTAGE=3,
    PAIEMENT_FRAIS_FIXE=0,
)
class PaiementsTestCase(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMPORAIRE, ignore_errors=True)

    def setUp(self):
        cache.clear()
        PrestataireSimule.reinitialiser()
        self.admin = Utilisateur.objects.create_superuser(
            telephone="92999999", password="MotDePasseAdmin-Tres-Solide-2026", role="admin"
        )
        self.vendeur_user = Utilisateur.objects.create_user(
            telephone="92111111", role="vendeur", nom_complet="Boutique"
        )
        self.autre_vendeur = Utilisateur.objects.create_user(
            telephone="92555555", role="vendeur", nom_complet="Autre"
        )
        self.livreur_user = Utilisateur.objects.create_user(
            telephone="92222222", role="livreur", nom_complet="Kossi"
        )
        livreur = self.livreur_user.livreur
        livreur.statut_verification = "valide"
        livreur.statut_disponibilite = "en_livraison"
        livreur.operateur_mobile_money = "mixx"
        livreur.numero_mobile_money = "+22892222222"
        livreur.mobile_money_verifie = True
        livreur.save()
        self.course = self.creer_course(statut="acceptee")

    def creer_course(self, statut="acceptee", prix=2000):
        course = Course.objects.create(
            vendeur=self.vendeur_user.vendeur,
            livreur=self.livreur_user.livreur if statut != "en_attente" else None,
            destinataire_nom="Adjo",
            destinataire_telephone="+22890444444",
            adresse_depart="Tokoin",
            zone_depart="Tokoin",
            adresse_arrivee="Bè",
            zone_arrivee="Bè",
            description_colis="Vêtements",
            prix_livraison=prix,
            statut=statut,
        )
        course.definir_pin("4821")
        course.save(update_fields=["code_pin_hash", "code_pin_apercu"])
        creer_paiements(course)
        return course

    def payer(self, course=None, cle="cle-paiement-0001", utilisateur=None):
        course = course or self.course
        self.client.force_authenticate(utilisateur or self.vendeur_user)
        return self.client.post(
            f"/api/courses/{course.id}/paiement/",
            {"operateur": "flooz", "numero": "92111111", "cle_idempotence": cle},
            format="json",
        )

    def transaction_paiement(self, course=None):
        return (course or self.course).transactions.filter(
            type="paiement_vendeur"
        ).latest("cree_le")

    def confirmer_chez_prestataire(self, transaction_paiement, montant=None):
        PrestataireSimule.definir_etat(
            transaction_paiement.reference_prestataire, "confirmee", montant
        )

    def notifier(self, evenement, reference, signature=None):
        corps = json.dumps({"evenement": evenement, "reference": reference}).encode()
        self.client.force_authenticate(None)
        return self.client.generic(
            "POST",
            "/api/paiements/notifications/simule/",
            corps,
            content_type="application/json",
            HTTP_X_WONA_SIGNATURE=signature or PrestataireSimule.signer(corps),
        )

    def payer_et_confirmer(self, course=None):
        course = course or self.course
        self.payer(course)
        transaction_paiement = self.transaction_paiement(course)
        self.confirmer_chez_prestataire(transaction_paiement)
        self.notifier(f"evt-{transaction_paiement.id}", transaction_paiement.reference_prestataire)
        course.refresh_from_db()
        return course

    def livrer(self, course):
        course.statut = "en_livraison"
        course.remise_confirmee_par_vendeur = True
        course.save()
        self.client.force_authenticate(self.livreur_user)
        return self.client.post(
            f"/api/courses/{course.id}/confirmer_livraison/",
            {"pin": "4821", "preuve": photo_png()},
            format="multipart",
        )

    def assert_ecritures_equilibrees(self, course):
        for transaction_paiement in course.transactions.filter(statut="confirmee"):
            lignes = transaction_paiement.ecritures.all()
            debits = sum(e.montant for e in lignes if e.sens == "debit")
            credits = sum(e.montant for e in lignes if e.sens == "credit")
            self.assertEqual(debits, credits)


class PrixEtCommissionTests(PaiementsTestCase):
    def publier(self, prix, methode="mixx"):
        self.client.force_authenticate(self.vendeur_user)
        return self.client.post(
            "/api/courses/",
            {
                "destinataire_nom": "Adjo",
                "destinataire_telephone": "90444444",
                "adresse_depart": "Tokoin",
                "adresse_arrivee": "Bè",
                "description_colis": "Colis",
                "taille_colis": "petit",
                "prix_livraison": prix,
                "methode_paiement": methode,
                "distance_estimee_km": "999",
                "urgence": "normale",
            },
            format="json",
        )

    def test_prix_hors_bornes_refuse(self):
        self.assertEqual(self.publier(400).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.publier(30000).status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.publier(500).status_code, status.HTTP_201_CREATED)

    def test_commission_fixe_figee_et_especes_ramenees_au_mobile_money(self):
        reponse = self.publier(2000, methode="especes")
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(reponse.data["methode_paiement"], "mixx")
        self.assertEqual(reponse.data["commission_wona"], "300")
        # La distance n'est plus acceptée du client.
        self.assertIsNone(reponse.data["distance_estimee_km"])

        params = ParametresPlateforme.charger()
        params.commission_fixe = 400
        params.save()
        course = Course.objects.get(pk=reponse.data["id"])
        self.assertEqual(course.commission_wona, 300)

    def test_modification_du_prix_recalcule_les_montants(self):
        course = self.creer_course(statut="en_attente")
        self.client.force_authenticate(self.vendeur_user)
        reponse = self.client.patch(
            f"/api/courses/{course.id}/", {"prix_livraison": 3000}, format="json"
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(
            course.paiements.get(type="livraison").montant, 3000
        )

    def test_parametres_commission_superieure_au_minimum_refuses(self):
        self.client.force_authenticate(self.admin)
        reponse = self.client.patch(
            "/api/administration/parametres/",
            {"commission_fixe": 600},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_montants_affiches_au_vendeur(self):
        self.client.force_authenticate(self.vendeur_user)
        montants = self.client.get(f"/api/courses/{self.course.id}/paiement/").data[
            "montants"
        ]
        self.assertEqual(
            montants,
            {
                "prix": 2000,
                "frais": 60,
                "total_a_payer": 2060,
                "commission_wona": 300,
                "net_livreur": 1700,
            },
        )


class PaiementVendeurTests(PaiementsTestCase):
    def test_seul_le_vendeur_de_la_course_paie(self):
        livreur = self.payer(utilisateur=self.livreur_user)
        self.assertEqual(livreur.status_code, status.HTTP_403_FORBIDDEN)
        autre = self.payer(utilisateur=self.autre_vendeur)
        self.assertEqual(autre.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(TransactionPaiement.objects.exists())

    def test_paiement_impossible_avant_acceptation(self):
        course = self.creer_course(statut="en_attente")
        self.assertEqual(self.payer(course).status_code, status.HTTP_400_BAD_REQUEST)

    def test_retour_du_mobile_ne_suffit_pas(self):
        reponse = self.payer()
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        transaction_paiement = self.transaction_paiement()
        self.assertEqual(transaction_paiement.statut, "en_attente")
        self.assertEqual(transaction_paiement.montant, 2060)
        self.course.refresh_from_db()
        self.assertIsNone(self.course.paiement_confirme_le)

        # Le livreur ne peut pas partir tant que rien n'est confirmé.
        self.client.force_authenticate(self.livreur_user)
        depart = self.client.post(
            f"/api/courses/{self.course.id}/transition/",
            {"statut": "en_route_retrait"},
            format="json",
        )
        self.assertEqual(depart.status_code, status.HTTP_400_BAD_REQUEST)

    def test_double_appui_et_cles_multiples_sans_double_paiement(self):
        premier = self.payer(cle="cle-paiement-AAAA")
        rejoue = self.payer(cle="cle-paiement-AAAA")
        autre_cle = self.payer(cle="cle-paiement-BBBB")
        for reponse in (premier, rejoue, autre_cle):
            self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            self.course.transactions.filter(type="paiement_vendeur").count(), 1
        )

    def test_confirmation_par_relecture_puis_depart(self):
        self.payer()
        self.confirmer_chez_prestataire(self.transaction_paiement())
        self.client.force_authenticate(self.vendeur_user)
        etat = self.client.get(f"/api/courses/{self.course.id}/paiement/")
        self.assertIsNotNone(etat.data["paiement_confirme_le"])
        self.course.refresh_from_db()
        self.assertEqual(self.course.paiements.get(type="livraison").statut, "paye")
        self.assertEqual(solde_fonds_course(self.course), 2000)
        self.assert_ecritures_equilibrees(self.course)

        self.client.force_authenticate(self.livreur_user)
        depart = self.client.post(
            f"/api/courses/{self.course.id}/transition/",
            {"statut": "en_route_retrait"},
            format="json",
        )
        self.assertEqual(depart.status_code, status.HTTP_200_OK)

    def test_paiement_refuse_puis_nouvel_essai(self):
        PrestataireSimule.forcer_prochain_resultat("echouee")
        self.payer(cle="cle-paiement-REFUS")
        self.assertEqual(self.transaction_paiement().statut, "echouee")
        self.course.refresh_from_db()
        self.assertIsNone(self.course.paiement_confirme_le)

        self.payer(cle="cle-paiement-ESSAI2")
        self.confirmer_chez_prestataire(self.transaction_paiement())
        self.client.force_authenticate(self.vendeur_user)
        self.client.get(f"/api/courses/{self.course.id}/paiement/")
        self.course.refresh_from_db()
        self.assertIsNotNone(self.course.paiement_confirme_le)

    def test_paiement_expire_chez_le_prestataire(self):
        self.payer()
        transaction_paiement = self.transaction_paiement()
        PrestataireSimule.definir_etat(transaction_paiement.reference_prestataire, "annulee")
        self.client.force_authenticate(self.vendeur_user)
        self.client.get(f"/api/courses/{self.course.id}/paiement/")
        transaction_paiement.refresh_from_db()
        self.assertEqual(transaction_paiement.statut, "annulee")

    def test_montant_incoherent_jamais_confirme(self):
        self.payer()
        transaction_paiement = self.transaction_paiement()
        self.confirmer_chez_prestataire(transaction_paiement, montant=100)
        self.client.force_authenticate(self.vendeur_user)
        self.client.get(f"/api/courses/{self.course.id}/paiement/")
        transaction_paiement.refresh_from_db()
        self.assertEqual(transaction_paiement.statut, "echouee")
        self.assertFalse(EcritureComptable.objects.exists())

    def test_delai_depasse_ne_vaut_pas_echec(self):
        # Le prestataire a pu exécuter l'ordre : l'opération reste en attente
        # et se retrouve grâce à sa référence marchand.
        with mock.patch.object(
            PrestataireSimule, "initier_paiement", side_effect=TimeoutError
        ):
            self.payer(cle="cle-paiement-DELAI")
        transaction_paiement = self.transaction_paiement()
        self.assertEqual(transaction_paiement.statut, "en_attente")
        self.assertIsNone(transaction_paiement.reference_prestataire)

        # Pas de second paiement possible pendant ce temps.
        self.payer(cle="cle-paiement-AUTRE")
        self.assertEqual(
            self.course.transactions.filter(type="paiement_vendeur").count(), 1
        )

        # Jamais reçu par le prestataire après 15 minutes : annulé, on peut
        # recommencer.
        TransactionPaiement.objects.filter(pk=transaction_paiement.pk).update(
            cree_le=timezone.now() - timedelta(minutes=20)
        )
        self.client.force_authenticate(self.vendeur_user)
        self.client.get(f"/api/courses/{self.course.id}/paiement/")
        transaction_paiement.refresh_from_db()
        self.assertEqual(transaction_paiement.statut, "annulee")
        self.assertEqual(
            self.payer(cle="cle-paiement-NOUVEAU").status_code, status.HTTP_201_CREATED
        )

    def test_confirmation_sans_montant_refusee(self):
        self.payer()
        transaction_paiement = self.transaction_paiement()
        resultat = ResultatPrestataire(statut="confirmee", montant=None, devise=None)
        with mock.patch.object(PrestataireSimule, "verifier", return_value=resultat):
            self.client.force_authenticate(self.vendeur_user)
            self.client.get(f"/api/courses/{self.course.id}/paiement/")
        transaction_paiement.refresh_from_db()
        self.assertEqual(transaction_paiement.statut, "en_attente")
        self.assertFalse(EcritureComptable.objects.exists())


class NotificationsTests(PaiementsTestCase):
    def setUp(self):
        super().setUp()
        self.payer()
        self.transaction = self.transaction_paiement()

    def test_notification_falsifiee_refusee(self):
        self.confirmer_chez_prestataire(self.transaction)
        reponse = self.notifier(
            "evt-faux", self.transaction.reference_prestataire, signature="0" * 64
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)
        self.transaction.refresh_from_db()
        self.assertEqual(self.transaction.statut, "en_attente")
        # Rien n'est stocké pour une requête non authentifiée.
        self.assertFalse(EvenementWebhook.objects.exists())

    def test_notification_seule_ne_confirme_pas(self):
        # Signature valide, mais le prestataire ne confirme pas le paiement.
        reponse = self.notifier("evt-1", self.transaction.reference_prestataire)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.transaction.refresh_from_db()
        self.assertEqual(self.transaction.statut, "en_attente")

    def test_notification_rejouee_sans_double_effet(self):
        self.confirmer_chez_prestataire(self.transaction)
        premiere = self.notifier("evt-2", self.transaction.reference_prestataire)
        rejouee = self.notifier("evt-2", self.transaction.reference_prestataire)
        tardive = self.notifier("evt-3", self.transaction.reference_prestataire)
        self.assertEqual(premiere.data["statut"], "confirmee")
        self.assertEqual(rejouee.data["statut"], "deja_traite")
        self.assertEqual(tardive.data["statut"], "confirmee")
        self.assertEqual(self.transaction.ecritures.count(), 3)

    def test_reference_inconnue_et_prestataire_inactif(self):
        inconnue = self.notifier("evt-4", "SIM-inconnue")
        self.assertEqual(inconnue.data["statut"], "transaction_inconnue")
        autre = self.client.post(
            "/api/paiements/notifications/cinetpay/", {}, format="json"
        )
        self.assertEqual(autre.status_code, status.HTTP_404_NOT_FOUND)


class VersementEtRemboursementTests(PaiementsTestCase):
    def test_versement_au_livreur_apres_livraison(self):
        course = self.payer_et_confirmer()
        reponse = self.livrer(course)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        versement = course.transactions.get(type="versement_livreur")
        self.assertEqual(versement.statut, "confirmee")
        self.assertEqual(versement.montant, 1700)
        self.assertEqual(versement.numero, "+22892222222")
        self.assertEqual(course.paiements.get(type="commission").statut, "paye")
        self.assertEqual(solde_fonds_course(course), 0)
        self.assertEqual(
            sum(
                e.montant
                for e in EcritureComptable.objects.filter(
                    course=course, compte="commission_wona"
                )
            ),
            300,
        )
        self.assert_ecritures_equilibrees(course)
        # Un second déclenchement ne verse rien.
        self.assertIsNone(declencher_versement(course.id))
        self.assertEqual(course.transactions.filter(type="versement_livreur").count(), 1)

    def test_revenus_du_livreur_en_net(self):
        course = self.payer_et_confirmer()
        self.livrer(course)
        self.client.force_authenticate(self.livreur_user)
        stats = self.client.get("/api/courses/statistiques/").data
        self.assertEqual(stats["montant_livraisons"], 1700)
        self.assertEqual(stats["montant_brut"], 2000)

    def test_compte_non_verifie_bloque_le_versement_puis_relance(self):
        livreur = self.livreur_user.livreur
        livreur.mobile_money_verifie = False
        livreur.save()
        course = self.payer_et_confirmer()
        self.livrer(course)
        echec = course.transactions.get(type="versement_livreur")
        self.assertEqual(echec.statut, "echouee")
        self.assertEqual(solde_fonds_course(course), 2000)

        self.client.force_authenticate(self.admin)
        url = f"/api/administration/livreurs/{livreur.id}/valider_mobile_money/"
        autre_numero = self.client.post(url, {"numero_mobile_money": "90000000"}, format="json")
        self.assertEqual(autre_numero.status_code, status.HTTP_409_CONFLICT)
        self.client.post(url, {"numero_mobile_money": "92222222"}, format="json")
        relance = self.client.post(f"/api/administration/transactions/{echec.id}/relancer/")
        self.assertEqual(relance.status_code, status.HTTP_201_CREATED)
        self.assertEqual(relance.data["statut"], "confirmee")
        self.assertEqual(solde_fonds_course(course), 0)

    def test_livreur_sans_compte_livraison_acquise_et_versement_trace(self):
        livreur = self.livreur_user.livreur
        livreur.operateur_mobile_money = ""
        livreur.numero_mobile_money = ""
        livreur.mobile_money_verifie = False
        livreur.save()
        course = self.payer_et_confirmer()
        reponse = self.livrer(course)
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        course.refresh_from_db()
        self.assertEqual(course.statut, "livree")
        echec = course.transactions.get(type="versement_livreur")
        self.assertEqual(echec.statut, "echouee")

        self.client.force_authenticate(self.admin)
        rapport = self.client.get("/api/administration/rapprochement/").data
        self.assertEqual(rapport["courses_livrees_non_versees"], 1)
        self.assertEqual(rapport["versements_echoues"], 1)

    def test_remboursement_echoue_puis_relance(self):
        course = self.payer_et_confirmer()
        PrestataireSimule.forcer_prochain_resultat("echouee")
        self.client.force_authenticate(self.vendeur_user)
        self.client.post(
            f"/api/courses/{course.id}/annuler/", {"motif": "Erreur"}, format="json"
        )
        echec = course.transactions.get(type="remboursement_vendeur")
        self.assertEqual(echec.statut, "echouee")
        self.client.force_authenticate(self.admin)
        rapport = self.client.get("/api/administration/rapprochement/").data
        self.assertEqual(rapport["courses_annulees_non_remboursees"], 1)
        relance = self.client.post(f"/api/administration/transactions/{echec.id}/relancer/")
        self.assertEqual(relance.data["statut"], "confirmee")
        self.assertEqual(solde_fonds_course(course), 0)

    def test_simulation_par_l_admin_en_pilote(self):
        self.payer()
        transaction_paiement = self.transaction_paiement()
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            f"/api/administration/transactions/{transaction_paiement.id}/simuler/",
            {"statut": "confirmee"},
            format="json",
        )
        self.assertEqual(reponse.data["statut"], "confirmee")

    def test_versement_refuse_par_le_prestataire_puis_relance(self):
        course = self.payer_et_confirmer()
        PrestataireSimule.forcer_prochain_resultat("echouee")
        self.livrer(course)
        echec = course.transactions.get(type="versement_livreur")
        self.assertEqual(echec.statut, "echouee")
        self.client.force_authenticate(self.admin)
        relance = self.client.post(f"/api/administration/transactions/{echec.id}/relancer/")
        self.assertEqual(relance.data["statut"], "confirmee")

    def test_annulation_apres_paiement_rembourse_le_vendeur(self):
        course = self.payer_et_confirmer()
        self.client.force_authenticate(self.vendeur_user)
        self.client.post(
            f"/api/courses/{course.id}/annuler/", {"motif": "Client absent"}, format="json"
        )
        remboursement = course.transactions.get(type="remboursement_vendeur")
        self.assertEqual(remboursement.statut, "confirmee")
        self.assertEqual(remboursement.montant, 2000)
        self.assertEqual(remboursement.numero, "+22892111111")
        self.assertEqual(solde_fonds_course(course), 0)
        self.assertFalse(course.transactions.filter(type="versement_livreur").exists())

    def test_paiement_confirme_apres_annulation_est_rembourse(self):
        self.payer()
        transaction_paiement = self.transaction_paiement()
        self.client.force_authenticate(self.vendeur_user)
        self.client.post(
            f"/api/courses/{self.course.id}/annuler/", {"motif": "Erreur"}, format="json"
        )
        self.confirmer_chez_prestataire(transaction_paiement)
        self.notifier("evt-tardif", transaction_paiement.reference_prestataire)
        self.assertEqual(
            self.course.transactions.get(type="remboursement_vendeur").statut, "confirmee"
        )
        self.assertEqual(solde_fonds_course(self.course), 0)

    def test_litige_tranche_une_seule_fois(self):
        course = self.payer_et_confirmer()
        course.statut = "litige"
        course.save()
        self.client.force_authenticate(self.admin)
        url = f"/api/administration/courses/{course.id}/resoudre_litige/"
        decision = self.client.post(
            url, {"decision": "rembourser_vendeur", "motif": "Colis perdu"}, format="json"
        )
        self.assertEqual(decision.status_code, status.HTTP_200_OK)
        course.refresh_from_db()
        self.assertEqual(course.statut, "echouee")
        self.assertIsNone(course.livree_le)
        self.assertEqual(
            course.historique_statuts.order_by("-date_creation").first().nouveau_statut,
            "echouee",
        )
        self.assertTrue(
            self.vendeur_user.notifications.filter(titre="Litige tranché").exists()
        )
        seconde = self.client.post(
            url, {"decision": "verser_livreur", "motif": "Erreur"}, format="json"
        )
        self.assertEqual(seconde.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(solde_fonds_course(course), 0)
        self.assertFalse(course.transactions.filter(type="versement_livreur").exists())

    def test_litige_verse_au_livreur_clot_en_livree(self):
        course = self.payer_et_confirmer()
        course.statut = "litige"
        course.save()
        self.client.force_authenticate(self.admin)
        reponse = self.client.post(
            f"/api/administration/courses/{course.id}/resoudre_litige/",
            {"decision": "verser_livreur", "motif": "Preuve de livraison"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        course.refresh_from_db()
        self.assertEqual(course.statut, "livree")
        self.assertIsNotNone(course.livree_le)
        self.assertEqual(course.date_livraison, course.livree_le)
        versement = course.transactions.get(type="versement_livreur")
        self.assertEqual(versement.statut, "confirmee")
        self.assertEqual(versement.montant, 1700)
        self.assertEqual(solde_fonds_course(course), 0)
        self.assertEqual(
            course.historique_statuts.order_by("-date_creation").first().nouveau_statut,
            "livree",
        )

    def test_litige_rembourse_puis_relance_sur_course_echouee(self):
        course = self.payer_et_confirmer()
        course.statut = "litige"
        course.save()
        PrestataireSimule.forcer_prochain_resultat("echouee")
        self.client.force_authenticate(self.admin)
        decision = self.client.post(
            f"/api/administration/courses/{course.id}/resoudre_litige/",
            {"decision": "rembourser_vendeur", "motif": "Colis perdu"},
            format="json",
        )
        self.assertEqual(decision.status_code, status.HTTP_200_OK)
        echec = course.transactions.get(type="remboursement_vendeur")
        self.assertEqual(echec.statut, "echouee")
        course.refresh_from_db()
        self.assertEqual(course.statut, "echouee")
        relance = self.client.post(
            f"/api/administration/transactions/{echec.id}/relancer/"
        )
        self.assertEqual(relance.status_code, status.HTTP_201_CREATED)
        self.assertEqual(relance.data["statut"], "confirmee")
        self.assertEqual(solde_fonds_course(course), 0)

    def test_paiement_manuel_du_prix_interdit_a_l_admin(self):
        self.client.force_authenticate(self.admin)
        ligne = self.course.paiements.get(type="livraison")
        reponse = self.client.post(
            f"/api/administration/paiements/{ligne.id}/mettre_a_jour/",
            {"statut": "paye"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_400_BAD_REQUEST)

    def test_rapprochement(self):
        course = self.payer_et_confirmer()
        self.livrer(course)
        self.client.force_authenticate(self.admin)
        rapport = self.client.get("/api/administration/rapprochement/").data
        self.assertEqual(rapport["soldes"]["commission_wona"], 300)
        self.assertEqual(rapport["soldes"]["fonds_courses"], 0)
        self.assertEqual(rapport["courses_livrees_non_versees"], 0)


class GrandLivreEtProfilTests(PaiementsTestCase):
    def test_ecritures_immuables(self):
        self.payer_et_confirmer()
        ecriture = EcritureComptable.objects.first()
        ecriture.montant = 1
        with self.assertRaises(PermissionError):
            ecriture.save()
        with self.assertRaises(PermissionError):
            ecriture.delete()
        with self.assertRaises(PermissionError):
            EcritureComptable.objects.all().update(montant=1)
        with self.assertRaises(PermissionError):
            EcritureComptable.objects.all().delete()

    def test_changement_de_numero_suspend_les_versements(self):
        self.client.force_authenticate(self.livreur_user)
        reponse = self.client.patch(
            "/api/livreurs/profil/",
            {"operateur_mobile_money": "flooz", "numero_mobile_money": "99887766"},
            format="json",
        )
        self.assertEqual(reponse.status_code, status.HTTP_200_OK)
        self.assertEqual(reponse.data["numero_mobile_money"], "+22899887766")
        self.assertFalse(reponse.data["mobile_money_verifie"])

    @override_settings(PIN_SMS_DESTINATAIRE=True)
    def test_pin_envoye_par_sms_au_destinataire_si_active(self):
        envoyer_patch = mock.patch("core.sms.envoyer_sms")
        with envoyer_patch as envoyer, self.captureOnCommitCallbacks(execute=True):
            self.client.force_authenticate(self.vendeur_user)
            reponse = self.client.post(
                "/api/courses/",
                {
                    "destinataire_nom": "Adjo",
                    "destinataire_telephone": "90444444",
                    "adresse_depart": "Tokoin",
                    "adresse_arrivee": "Bè",
                    "description_colis": "Colis",
                    "prix_livraison": 1000,
                },
                format="json",
            )
        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertRegex(reponse.data["code_pin_livraison"], r"^\d{6}$")
        envoyer.assert_called_once()
        self.assertEqual(envoyer.call_args.args[0], "+22890444444")
        self.assertIn(reponse.data["code_pin_livraison"], envoyer.call_args.args[1])
