import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase


DOSSIER_API = Path(__file__).resolve().parent.parent
CLE_FACTICE = "test-" + "k" * 60


def charger_configuration(**variables):
    """Importe les réglages dans un processus neuf avec l'environnement donné."""

    environnement = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings"}
    environnement.update(variables)
    return subprocess.run(
        [sys.executable, "-c", "import django; django.setup()"],
        cwd=DOSSIER_API,
        env=environnement,
        capture_output=True,
        text=True,
        timeout=120,
    )


class GardeFousConfigurationTests(SimpleTestCase):
    def test_debug_refuse_sur_railway(self):
        resultat = charger_configuration(
            DEBUG="True", RAILWAY_ENVIRONMENT_NAME="production"
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("DEBUG ne doit jamais", resultat.stderr)

    def test_code_test_sans_liste_de_numeros_refuse_en_production(self):
        resultat = charger_configuration(
            DEBUG="False",
            SECRET_KEY=CLE_FACTICE,
            OTP_DEBUG_RETURN_CODE="False",
            OTP_TEST_CODE="482731",
            OTP_TEST_NUMEROS="",
            SMS_PROVIDER_URL="",
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("OTP_TEST_NUMEROS", resultat.stderr)

    def test_production_valide_demarre(self):
        # Campagne de test fermée : prestataire simulé explicitement autorisé.
        resultat = charger_configuration(
            DEBUG="False",
            SECRET_KEY=CLE_FACTICE,
            OTP_DEBUG_RETURN_CODE="False",
            OTP_TEST_CODE="",
            SMS_PROVIDER_URL="https://sms.example.test/envoi",
            PAIEMENT_PRESTATAIRE="simule",
            PAIEMENT_SIMULE_AUTORISE="True",
            PAIEMENT_SIMULE_SECRET="s" * 40,
            PAIEMENT_SIMULE_AUTO_CONFIRMER="False",
        )
        self.assertEqual(resultat.returncode, 0, resultat.stderr)

    def test_paiement_simule_auto_confirme_refuse_en_production(self):
        resultat = charger_configuration(
            DEBUG="False",
            SECRET_KEY=CLE_FACTICE,
            OTP_DEBUG_RETURN_CODE="False",
            SMS_PROVIDER_URL="https://sms.example.test/envoi",
            PAIEMENT_PRESTATAIRE="simule",
            PAIEMENT_SIMULE_AUTORISE="True",
            PAIEMENT_SIMULE_SECRET="s" * 40,
            PAIEMENT_SIMULE_AUTO_CONFIRMER="True",
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("AUTO_CONFIRMER", resultat.stderr)

    def test_secret_simule_par_defaut_refuse_en_production(self):
        resultat = charger_configuration(
            DEBUG="False",
            SECRET_KEY=CLE_FACTICE,
            OTP_DEBUG_RETURN_CODE="False",
            SMS_PROVIDER_URL="https://sms.example.test/envoi",
            PAIEMENT_PRESTATAIRE="simule",
            PAIEMENT_SIMULE_AUTORISE="True",
            PAIEMENT_SIMULE_SECRET="dev-only-secret-de-signature-simule",
            PAIEMENT_SIMULE_AUTO_CONFIRMER="False",
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("PAIEMENT_SIMULE_SECRET", resultat.stderr)

    def test_paiement_simule_refuse_en_production_sans_autorisation(self):
        resultat = charger_configuration(
            DEBUG="False",
            SECRET_KEY=CLE_FACTICE,
            OTP_DEBUG_RETURN_CODE="False",
            SMS_PROVIDER_URL="https://sms.example.test/envoi",
            PAIEMENT_PRESTATAIRE="simule",
            PAIEMENT_SIMULE_AUTORISE="False",
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("PAIEMENT_SIMULE_AUTORISE", resultat.stderr)

    def test_stockage_objet_sans_identifiants_refuse(self):
        resultat = charger_configuration(
            DEBUG="False",
            SECRET_KEY=CLE_FACTICE,
            OTP_DEBUG_RETURN_CODE="False",
            SMS_PROVIDER_URL="https://sms.example.test/envoi",
            PAIEMENT_PRESTATAIRE="simule",
            PAIEMENT_SIMULE_AUTORISE="True",
            PAIEMENT_SIMULE_SECRET="s" * 40,
            PAIEMENT_SIMULE_AUTO_CONFIRMER="False",
            STORAGE_S3_BUCKET="wona-prive",
            STORAGE_S3_ENDPOINT_URL="https://compte.r2.cloudflarestorage.com",
            STORAGE_S3_ACCESS_KEY_ID="",
            STORAGE_S3_SECRET_ACCESS_KEY="",
        )
        self.assertNotEqual(resultat.returncode, 0)
        self.assertIn("STORAGE_S3_ACCESS_KEY_ID", resultat.stderr)

    def test_file_de_taches_en_base_activee(self):
        resultat = charger_configuration(
            DEBUG="True",
            TACHES_BASE_DE_DONNEES="True",
        )
        self.assertEqual(resultat.returncode, 0, resultat.stderr)
