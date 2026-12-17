from unittest import mock

from django.core.cache import cache
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import AppareilNotification, CodeOTP, Utilisateur
from core.models import Notification, TicketPush
from core.push import envoyer_notification_push, traiter_recus_push
from core.utils import notifier


class EchecSmsOTPTests(APITestCase):
    def setUp(self):
        cache.clear()

    @override_settings(OTP_DEBUG_RETURN_CODE=True)
    def test_echec_envoi_sms_renvoie_503_et_aucun_code(self):
        with mock.patch("accounts.views.envoyer_sms", return_value=False):
            reponse = self.client.post(
                "/api/auth/otp/demande/",
                {"telephone": "90556677", "role": "vendeur"},
                format="json",
            )
        self.assertEqual(
            reponse.status_code, status.HTTP_503_SERVICE_UNAVAILABLE
        )
        self.assertIn("detail", reponse.data)
        self.assertFalse(
            CodeOTP.objects.filter(telephone="+22890556677").exists()
        )

    @override_settings(OTP_DEBUG_RETURN_CODE=True)
    def test_envoi_sms_reussi_renvoie_202(self):
        with mock.patch("accounts.views.envoyer_sms", return_value=True):
            reponse = self.client.post(
                "/api/auth/otp/demande/",
                {"telephone": "90556678", "role": "vendeur"},
                format="json",
            )
        self.assertEqual(reponse.status_code, status.HTTP_202_ACCEPTED)
        self.assertTrue(
            CodeOTP.objects.filter(
                telephone="+22890556678", utilise=False
            ).exists()
        )


@override_settings(EXPO_PUSH_ENABLED=True)
class PushExpoTests(APITestCase):
    def setUp(self):
        self.utilisateur = Utilisateur.objects.create_user(
            telephone="96111111", role="vendeur", nom_complet="Boutique"
        )
        self.appareil_a = AppareilNotification.objects.create(
            utilisateur=self.utilisateur,
            jeton="ExponentPushToken[a]",
            plateforme="android",
        )
        self.appareil_b = AppareilNotification.objects.create(
            utilisateur=self.utilisateur,
            jeton="ExponentPushToken[b]",
            plateforme="android",
        )
        self.appareil_c = AppareilNotification.objects.create(
            utilisateur=self.utilisateur,
            jeton="ExponentPushToken[c]",
            plateforme="android",
        )
        self.notification = Notification.objects.create(
            utilisateur=self.utilisateur,
            titre="Titre",
            message="Message",
        )

    @mock.patch("core.push.TAILLE_LOT", 2)
    @mock.patch("core.push._poster_api")
    def test_envoi_par_lots_et_desactivation_des_jetons_morts(self, poster):
        def reponse(url, messages):
            tickets = []
            for message in messages:
                if message["to"] == self.appareil_b.jeton:
                    tickets.append(
                        {
                            "status": "error",
                            "details": {"error": "DeviceNotRegistered"},
                        }
                    )
                else:
                    tickets.append(
                        {"status": "ok", "id": f"ticket-{message['to']}"}
                    )
            return {"data": tickets}

        poster.side_effect = reponse
        envoyer_notification_push(self.notification)

        self.assertEqual(poster.call_count, 2)
        tailles = [len(appel.args[1]) for appel in poster.call_args_list]
        self.assertTrue(all(taille <= 2 for taille in tailles))
        self.assertEqual(sum(tailles), 3)
        self.assertFalse(
            AppareilNotification.objects.get(pk=self.appareil_b.pk).actif
        )
        self.assertTrue(
            AppareilNotification.objects.get(pk=self.appareil_a.pk).actif
        )
        self.assertEqual(
            TicketPush.objects.filter(
                ticket_id__startswith="ticket-ExponentPushToken"
            ).count(),
            2,
        )

    def test_accuses_de_reception_traites_et_jeton_mort_desactive(self):
        ticket_ok = TicketPush.objects.create(
            ticket_id="ticket-ok",
            appareil=self.appareil_a,
            notification=self.notification,
        )
        ticket_ko = TicketPush.objects.create(
            ticket_id="ticket-ko",
            appareil=self.appareil_b,
            notification=self.notification,
        )
        with mock.patch(
            "core.push._poster_api",
            return_value={
                "data": {
                    "ticket-ok": {"status": "ok"},
                    "ticket-ko": {
                        "status": "error",
                        "details": {"error": "DeviceNotRegistered"},
                    },
                }
            },
        ) as poster:
            statistiques = traiter_recus_push()

        self.assertEqual(
            statistiques, {"traites": 2, "jetons_desactives": 1}
        )
        self.assertEqual(
            set(poster.call_args.args[1]["ids"]), {"ticket-ok", "ticket-ko"}
        )
        ticket_ok.refresh_from_db()
        ticket_ko.refresh_from_db()
        self.assertEqual(ticket_ok.statut, "ok")
        self.assertIsNotNone(ticket_ok.traite_le)
        self.assertEqual(ticket_ko.statut, "erreur")
        self.assertIsNotNone(ticket_ko.traite_le)
        self.assertFalse(
            AppareilNotification.objects.get(pk=self.appareil_b.pk).actif
        )
        self.assertTrue(
            AppareilNotification.objects.get(pk=self.appareil_c.pk).actif
        )

    @mock.patch("core.push._poster_api")
    def test_notifier_declenche_lenvoi_push_apres_commit(self, poster):
        poster.return_value = {"data": [{"status": "ok", "id": "ticket-1"}]}
        with self.captureOnCommitCallbacks(execute=True):
            notifier(self.utilisateur, "Nouvelle course", "Détails")
        self.assertTrue(poster.called)
