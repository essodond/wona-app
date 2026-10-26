# WONA — Rapport de preuves, lot 1 (sécurité backend)

Date : 26/10/2026 · Périmètre : `wona-backend/` uniquement. Les fichiers mobiles et l'admin web n'ont pas été modifiés.
Statut : **terminé, non commité** (en attente de votre accord pour le commit).

## 1. Corrections réalisées

| ID | Correction | Fichiers principaux |
|---|---|---|
| L1.1 | Les échecs OTP sont enregistrés hors du rollback. Après 5 codes faux, le code est inutilisable. | `accounts/views.py` |
| L1.2 | Plafond par numéro : 3 demandes par 15 min et 10 par jour, compté en base (indépendant de l'IP et du worker). Les demandes avec un autre rôle comptent aussi, ce qui empêche l'énumération des comptes. | `accounts/views.py`, `config/settings.py` |
| L1.3 | `NUM_PROXIES` (défaut 1 hors debug) pour le throttling DRF. L'adresse IP d'audit est lue au même endroit et son format est validé. | `config/settings.py`, `core/utils.py` |
| L1.4 | `DEBUG` vaut `False` par défaut et l'API refuse de démarrer si `DEBUG` est actif sur Railway. `OTP_TEST_CODE` ne s'applique plus qu'aux numéros de `OTP_TEST_NUMEROS`, obligatoire hors debug. Les numéros sont masqués dans les journaux SMS. | `config/settings.py`, `core/sms.py` |
| L1.5 | Compteur `pin_echecs` par course : 5 échecs font passer la course en litige, libèrent le livreur et notifient le vendeur. Le compteur repart à zéro si l'admin rouvre la course. `code_pin_hash` est retiré de l'API admin. | `courses/services.py`, `courses/models.py`, `core/serializers.py` |
| L1.6 | Un livreur non validé ne voit plus les demandes ouvertes. Les paiements et l'historique sont masqués aux non-participants. | `courses/views.py`, `courses/serializers.py` |
| L1.7 | Signalements réservés aux participants, enregistrés de façon atomique, limités à 20 par heure, avec fichier validé. | `courses/views.py`, `courses/services.py` |
| L1.8 | Validation commune des fichiers : taille, extension et signature binaire pour les documents. Nom de fichier aléatoire, avec une liste d'extensions sûres. Seuls les nouveaux envois sont validés. | `core/fichiers.py`, modèles |
| L1.9 | La fiche livreur exposée au vendeur ne contient plus les pièces d'identité. Sa position n'est visible que pendant la course. | `courses/serializers.py` |
| L1.10 | Retour 404 au lieu de 500 pour une ressource introuvable, 400 sur `prix_min` invalide, même réponse quel que soit le rôle du numéro (anti-énumération). | `core/exceptions.py`, `courses/views.py`, `accounts/views.py` |
| (avancé du lot 2) | Le livreur est libéré dans la même transaction qu'une annulation, un litige ou tout statut terminal. Il ne reste plus bloqué en livraison. | `courses/services.py` |

Migrations : `accounts/0003`, `courses/0004`, `livreurs/0004`, `vendeurs/0003`. Elles sont **additives** : un `AddField pin_echecs` avec la valeur par défaut 0, et des `AlterField` qui ne changent que `upload_to` et les validateurs, sans modification SQL. Elles sont réversibles.

## 2. Preuves d'exécution

| Commande (depuis `wona-backend`) | Résultat |
|---|---|
| `.venv\Scripts\python.exe manage.py test accounts courses core vendeurs livreurs --noinput` | **45 tests, OK** (20 avant le lot, 25 ajoutés) |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py check --deploy` (DEBUG=False, variables factices) | 0 problème |
| `manage.py test core.tests_configuration` (processus séparés) | 3/3 OK : DEBUG refusé sur Railway, code de test sans liste refusé, configuration de production valide acceptée |

Nouveaux tests : `accounts/tests.py` (verrouillage OTP, plafond, plafond identique pour un autre rôle, code de test hors liste, contournement par X-Forwarded-For, adresse IP), `courses/tests_securite.py` (13 tests : PIN, visibilité, fiche livreur, signalements, fichiers, libération du livreur, 404/400) et `core/tests_configuration.py`.

## 3. Revues indépendantes

- **Contre-audit sécurité** : E1 à E5, M1, M2, M4 et F6 sont **fermés**. M3 et F1 étaient partiellement fermés ; F1 est fermé depuis (plafond compté pour tous les rôles). Verdict : **non bloquant** pour le lot 2.
- **Revue de code** : verdict **approuvé avec réserves**. Corrigé : énumération par le plafond (majeur), validation des fichiers déjà stockés, journalisation des 404 internes, erreurs par champ conservées, remise à zéro de `pin_echecs`.

## 4. Non vérifié / limites

- **Tests sur PostgreSQL** : la suite tourne sur SQLite, où `select_for_update` n'a aucun effet. Les verrous ne sont pas testés réellement. À couvrir par la CI (lot 3).
- **Valeur réelle de `NUM_PROXIES` sur Railway** : 1 est supposé. Une valeur fausse rouvre le contournement (si trop haute) ou bloque tous les clients (si 0). À vérifier en préproduction avant toute mise en ligne.
- **Contrôle sur le code d'origine** : faire tourner les nouveaux tests sur le code d'avant le lot (pour prouver qu'ils échouent bien) a été refusé par la politique de permissions. L'efficacité des tests repose donc sur l'analyse du code.

## 5. Risques résiduels, reportés

| Risque | Lot |
|---|---|
| PIN à 4 chiffres (l'écran mobile impose 4 chiffres). Le passer à 6 réduirait le risque résiduel de 5/10 000 par course. | 5 (mobile) |
| Déni de service ciblé : 10 demandes par jour bloquent la reconnexion d'une victime. Prévoir un plafond (numéro, IP), un délai progressif et un déblocage par le support. | 2 / 4 |
| Course concurrente sur le plafond OTP (quelques SMS en trop). Prévoir un verrou par numéro. | 4 |
| Uploads `photo_colis` et photos de profil non soumis au throttle `uploads`. Une limite de taille de corps est nécessaire au proxy. | 3 |
| Stockage objet privé des médias (disque éphémère). | 3 |
| Revalidation après remplacement d'un document ou modification du profil livreur. | 2 (décision D-07) |
| Quota Google Places par compte ; admin web (jetons, CSP, révocation). | 4 / 6 |
| Type mobile `DriverSummary` : `commentaire_verification`, `peut_accepter_course` et `date_inscription` ne sont plus renvoyés dans `livreur_detail`. Aucun écran ne les lit (vérifié par recherche dans le code). Il faut les rendre optionnels dans `src/types/api.ts`. | 5 |

## 6. Actions à mener avant le déploiement de ce lot

1. Sur Railway : définir `NUM_PROXIES` après vérification. S'assurer que `DEBUG` n'est **pas** défini ou vaut `False`. Si `OTP_TEST_CODE` est utilisé, renseigner `OTP_TEST_NUMEROS`, sinon l'API refusera de démarrer.
2. Appliquer les migrations (additives).
3. Commit et push : **soumis à votre accord**.
