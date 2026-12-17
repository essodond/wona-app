# WONA — Rapport de preuves, lot 4 (fonctionnement du service)

Date : 17/12/2026 · Branche `securite/lot1-backend` · Commit : `fc1ed47`.
Décisions appliquées (17/12/2026, propositions par défaut) : D-05, D-08 (partie
logicielle), D-10.

## 1. Réalisé

| ID | Réalisation | Fichiers |
|---|---|---|
| L4.1 | File de tâches PostgreSQL native Django 6 (`django.tasks` + `django-tasks-db`), activée par `TACHES_BASE_DE_DONNEES=True` ; worker `python manage.py db_worker`. Envoi push par lots de 100, lecture des reçus par lots (1 000 max), désactivation des jetons `DeviceNotRegistered` (`TicketPush`). | `core/taches.py`, `core/push.py`, `config/settings.py`, `core/tests_taches.py` |
| L4.2 | Expiration des courses en attente après 60 min (`DELAI_EXPIRATION_COURSE_MIN`) ; libération des courses dont le livreur n'est pas arrivé au retrait après 45 min (`DELAI_ARRIVEE_RETRAIT_MIN`) avec republication automatique aux livreurs disponibles. Commande planifiable `traiter_echeances`. | `courses/services.py`, `core/management/commands/traiter_echeances.py`, `courses/tests_service.py` |
| L4.3 | Notification push aux livreurs disponibles à chaque publication d'une course (et à la republication). | `courses/services.py`, `courses/views.py`, `courses/tests_service.py` |
| L4.4 | Envoi SMS déplacé dans une tâche ; en cas d'échec d'envoi OTP, l'API répond `503`, supprime le code et ne fait pas croire à un SMS envoyé. Passerelle HTTP réelle configurable par `SMS_PROVIDER_URL` / `SMS_PROVIDER_TOKEN` (compte à créer côté propriétaire). | `core/sms.py`, `accounts/views.py`, `core/tests_taches.py` |
| L4.x | Désistement du livreur avant retrait : la course repasse `en_attente` et est republiée ; un éventuel paiement déjà confirmé reste rattaché à la course pour le nouveau livreur (aucun remboursement n'est créé), avec historique et notifications. Commande planifiable `traiter_recus_push`. | `courses/services.py`, `core/management/commands/traiter_recus_push.py`, `courses/tests_service.py` |

## 2. Preuves d'exécution

| Commande | Résultat |
|---|---|
| Tests ciblés lot 4 (`courses.tests_service`, `core.tests_taches`) | 12 OK |
| Suite complète `manage.py test --noinput` après lot 6 | **111 tests OK**, 2 ignorés (PostgreSQL uniquement) |
| `manage.py makemigrations --check --dry-run` | `No changes detected` |

Couverture principale :

- publication : notification des livreurs disponibles uniquement ;
- expiration après 61 min, pas d'expiration à 10 min ;
- arrivée au retrait : libération à 46 min, pas de libération si acceptée récemment ;
- notifications au vendeur, à l'ancien livreur et aux autres livreurs disponibles ;
- désistement : retour à `en_attente`, livreur libéré, historique et notifications,
  absence de remboursement vendeur ;
- commande `traiter_echeances` : compteurs de sortie ;
- OTP : échec SMS → `503` sans code conservé, succès → `202` ;
- push : lots, désactivation d'un jeton mort, statut `ok` sur `TicketPush` ;
- reçus : mise à jour des statuts et désactivation ;
- `notifier` met bien une tâche push en file après commit.

## 3. Limites et points ouverts

- **Passerelle SMS réelle non choisie / non testée** : seul le contrat HTTP est prêt.
  Décision D-08 et coût SMS restent à trancher par le propriétaire.
- **Expo Push non testé sur appareil réel** ; nécessite un project ID et un build.
- **L4.5 (PIN par SMS au destinataire)** : option `PIN_SMS_DESTINATAIRE` existante et
  désactivée par défaut ; le SMS part par la file de tâches. Preuve photo obligatoire
  déjà en place (lot 2).
- **L4.6 (facturation hebdomadaire de la commission au livreur)** : non retenue dans le
  modèle validé D-01-B (commission prélevée sur le paiement de la course, pas de
  facturation séparée). Aucun développement.
- Worker et tâches planifiées à paramétrer sur Railway (guide d'exploitation).
