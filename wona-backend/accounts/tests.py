from django.core.cache import cache
from django.test import RequestFactory, override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from core.utils import adresse_ip

from .models import AppareilNotification, CodeOTP, Utilisateur


@override_settings(OTP_DEBUG_RETURN_CODE=True)
class AuthentificationOTPTests(APITestCase):
    def setUp(self):
        # Les limites de débit sont stockées dans le cache : on repart à zéro.
        cache.clear()

    @override_settings(
        OTP_DEBUG_RETURN_CODE=False,
        OTP_TEST_CODE="482731",
        OTP_TEST_NUMEROS=["+22890445566"],
        SMS_PROVIDER_URL="",
    )
    def test_code_partage_de_campagne_n_est_pas_expose_par_api(self):
        demande = self.client.post(
            "/api/auth/otp/demande/",
            {"telephone": "90 44 55 66", "role": "vendeur"},
            format="json",
        )
        self.assertEqual(demande.status_code, status.HTTP_202_ACCEPTED)
        self.assertNotIn("code_developpement", demande.data)

        verification = self.client.post(
            "/api/auth/otp/verification/",
            {
                "telephone": "90445566",
                "role": "vendeur",
                "code": "482731",
            },
            format="json",
        )
        self.assertEqual(verification.status_code, status.HTTP_200_OK)

    def test_creation_compte_et_reutilisation_du_code_interdite(self):
        demande = self.client.post(
            "/api/auth/otp/demande/",
            {"telephone": "90 12 34 56", "role": "vendeur"},
            format="json",
        )
        self.assertEqual(demande.status_code, status.HTTP_202_ACCEPTED)
        code = demande.data["code_developpement"]

        verification = self.client.post(
            "/api/auth/otp/verification/",
            {
                "telephone": "90123456",
                "role": "vendeur",
                "code": code,
                "nom": "Boutique Kékéli",
            },
            format="json",
        )
        self.assertEqual(verification.status_code, status.HTTP_200_OK)
        self.assertIn("access", verification.data)
        self.assertTrue(
            Utilisateur.objects.get(telephone="+22890123456").telephone_verifie
        )

        reutilisation = self.client.post(
            "/api/auth/otp/verification/",
            {
                "telephone": "90123456",
                "role": "vendeur",
                "code": code,
            },
            format="json",
        )
        self.assertEqual(reutilisation.status_code, status.HTTP_400_BAD_REQUEST)

    def test_un_numero_ne_peut_pas_changer_de_role(self):
        Utilisateur.objects.create_user(
            telephone="90112233",
            role="vendeur",
            telephone_verifie=True,
        )
        response = self.client.post(
            "/api/auth/otp/demande/",
            {"telephone": "90112233", "role": "livreur"},
            format="json",
        )
        # Même réponse que pour un numéro libre : le rôle n'est pas révélé.
        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(set(response.data), {"message", "expire_dans"})
        # La demande est tracée (plafond) mais aucun code utilisable n'existe.
        self.assertFalse(
            CodeOTP.objects.filter(telephone="+22890112233", utilise=False).exists()
        )


@override_settings(OTP_DEBUG_RETURN_CODE=True)
class ProtectionOTPTests(APITestCase):
    def setUp(self):
        cache.clear()

    def demander(self, telephone="90556677"):
        return self.client.post(
            "/api/auth/otp/demande/",
            {"telephone": telephone, "role": "vendeur"},
            format="json",
        )

    def verifier(self, code, telephone="90556677"):
        return self.client.post(
            "/api/auth/otp/verification/",
            {"telephone": telephone, "role": "vendeur", "code": code},
            format="json",
        )

    def test_cinq_codes_faux_verrouillent_le_code(self):
        code = self.demander().data["code_developpement"]
        faux = "000000" if code != "000000" else "111111"
        for _ in range(5):
            self.assertEqual(
                self.verifier(faux).status_code, status.HTTP_400_BAD_REQUEST
            )
        otp = CodeOTP.objects.get(telephone="+22890556677")
        # Avant correction, le rollback remettait ce compteur à 0.
        self.assertEqual(otp.tentatives, 5)
        self.assertTrue(otp.utilise)

        bon_code = self.verifier(code)
        self.assertEqual(bon_code.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Utilisateur.objects.filter(telephone="+22890556677").exists())

    def test_echec_compte_meme_apres_une_erreur(self):
        code = self.demander().data["code_developpement"]
        faux = "000000" if code != "000000" else "111111"
        self.verifier(faux)
        self.assertEqual(CodeOTP.objects.get().tentatives, 1)
        self.assertEqual(self.verifier(code).status_code, status.HTTP_200_OK)

    @override_settings(OTP_MAX_DEMANDES_15_MIN=3, OTP_MAX_DEMANDES_JOUR=10)
    def test_plafond_de_demandes_par_numero(self):
        for _ in range(3):
            self.assertEqual(self.demander().status_code, status.HTTP_202_ACCEPTED)
        refus = self.demander()
        self.assertEqual(refus.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(CodeOTP.objects.count(), 3)
        # Un autre numéro n'est pas affecté.
        self.assertEqual(
            self.demander("90556688").status_code, status.HTTP_202_ACCEPTED
        )

    @override_settings(OTP_MAX_DEMANDES_15_MIN=3, OTP_MAX_DEMANDES_JOUR=10)
    def test_plafond_identique_pour_un_numero_d_un_autre_role(self):
        # Sinon le plafond révélerait qu'un compte livreur existe.
        Utilisateur.objects.create_user(telephone="90556677", role="livreur")
        for _ in range(3):
            self.assertEqual(self.demander().status_code, status.HTTP_202_ACCEPTED)
        self.assertEqual(
            self.demander().status_code, status.HTTP_429_TOO_MANY_REQUESTS
        )

    @override_settings(
        OTP_DEBUG_RETURN_CODE=False,
        OTP_TEST_CODE="482731",
        OTP_TEST_NUMEROS=["+22890445566"],
    )
    def test_code_de_test_refuse_hors_liste_de_numeros(self):
        from unittest import mock

        with mock.patch("accounts.views.envoyer_sms", return_value=True):
            self.assertEqual(self.demander("90123400").status_code, 202)
        refus = self.verifier("482731", telephone="90123400")
        self.assertEqual(refus.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Utilisateur.objects.filter(telephone="+22890123400").exists())

    def test_x_forwarded_for_ne_contourne_pas_la_limite(self):
        statuts = []
        for numero in range(7):
            reponse = self.client.post(
                "/api/auth/admin/connexion/",
                {"telephone": "90000001", "mot_de_passe": "mauvais-mot-de-passe"},
                format="json",
                HTTP_X_FORWARDED_FOR=f"10.0.0.{numero}",
            )
            statuts.append(reponse.status_code)
        self.assertIn(status.HTTP_429_TOO_MANY_REQUESTS, statuts)


class AdresseIPTests(APITestCase):
    def requete(self, xff):
        return RequestFactory().get(
            "/", HTTP_X_FORWARDED_FOR=xff, REMOTE_ADDR="172.16.0.9"
        )

    @override_settings(NUM_PROXIES=1)
    def test_adresse_ajoutee_par_le_proxy_de_confiance(self):
        self.assertEqual(
            adresse_ip(self.requete("1.2.3.4, 41.207.1.10")), "41.207.1.10"
        )

    @override_settings(NUM_PROXIES=0)
    def test_sans_proxy_l_en_tete_est_ignore(self):
        self.assertEqual(adresse_ip(self.requete("1.2.3.4")), "172.16.0.9")

    @override_settings(NUM_PROXIES=1)
    def test_valeur_invalide_rejetee(self):
        self.assertIsNone(adresse_ip(self.requete("pas-une-ip")))


class AppareilNotificationTests(APITestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            telephone="90112233", role="vendeur"
        )
        self.client.force_authenticate(self.utilisateur)

    def enregistrer(self, jeton="ExponentPushToken[abc]"):
        return self.client.post(
            "/api/auth/appareil-notification/",
            {"jeton": jeton, "plateforme": "android", "actif": True},
            format="json",
        )

    def test_reenregistrement_du_meme_jeton_accepte(self):
        self.assertEqual(self.enregistrer().status_code, status.HTTP_201_CREATED)
        AppareilNotification.objects.update(actif=False)

        reponse = self.enregistrer()

        self.assertEqual(reponse.status_code, status.HTTP_201_CREATED)
        self.assertEqual(AppareilNotification.objects.count(), 1)
        self.assertTrue(AppareilNotification.objects.get().actif)

    def test_jeton_repris_par_un_autre_utilisateur(self):
        self.enregistrer()
        autre = Utilisateur.objects.create_user(telephone="90445566", role="livreur")
        self.client.force_authenticate(autre)

        self.assertEqual(self.enregistrer().status_code, status.HTTP_201_CREATED)
        self.assertEqual(AppareilNotification.objects.get().utilisateur, autre)
