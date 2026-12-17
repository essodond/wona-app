# Wona

Wona est une plateforme de livraison de proximité pour le Togo. Le dépôt contient trois applications reliées :

- une application mobile Expo SDK 58 pour les vendeurs et les livreurs ;
- une API Django 6 sécurisée ;
- un portail web séparé réservé à l’administrateur.

Le MVP couvre l’inscription OTP, les profils, les documents livreur, la validation administrative (avec confirmation du compte Mobile Money), la publication et l’acceptation unique des courses, l’expiration et la republication automatiques, le suivi des statuts (y compris `echouee`), les coordonnées masquées avant acceptation, le PIN à 6 chiffres de livraison, la preuve photo obligatoire, la messagerie, les notifications push, les paiements Mobile Money (Mixx by Yas / Flooz) avec commission fixe et grand livre, les avis, les incidents, les zones et les litiges.

## Prérequis

- Node.js 22.13 ou plus récent (ou 24.3+) ;
- Python 3.12 ou plus récent ;
- PostgreSQL en production ; SQLite suffit pour une démonstration locale ;
- Android Studio, un appareil Android, ou Xcode sur macOS.

## 1. Démarrer l’API

Depuis `wona-backend` :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser --telephone 90000000
python manage.py runserver 0.0.0.0:8000
```

En développement, `OTP_DEBUG_RETURN_CODE=True` renvoie le code dans la réponse API. En production, cette option doit être désactivée et `SMS_PROVIDER_URL` doit pointer vers une passerelle HTTP recevant :

```json
{
  "to": "+22890000000",
  "message": "Votre code Wona est …",
  "sender": "WONA"
}
```

Vérification de santé : `GET http://127.0.0.1:8000/api/health/`.

Préfixes : l’API est servie sous `/api/` (compatibilité) et `/api/v1/`. Pour les tâches asynchrones en production, activer `TACHES_BASE_DE_DONNEES=True` et lancer `python manage.py db_worker` ; les commandes planifiées sont `python manage.py traiter_echeances` et `python manage.py traiter_recus_push`. Voir `docs/exploitation/guide-deploiement-production.md`.

Stockage des fichiers : disque local par défaut ; configurer `STORAGE_S3_BUCKET` et les identifiants R2 pour un stockage privé avec URL signées. Migrer les fichiers existants avec `python manage.py migrer_media_vers_stockage`.

## 2. Démarrer l’application mobile

À la racine :

```powershell
Copy-Item .env.example .env
npm ci
npm start
```

Le projet utilise Expo SDK 58. Utilisez un Expo Go compatible avec ce SDK ou un
development build pour lancer l’application sur l’appareil physique.

Valeur de `EXPO_PUBLIC_API_URL` :

- émulateur Android : `http://10.0.2.2:8000/api` ;
- simulateur iOS : `http://127.0.0.1:8000/api` ;
- téléphone physique sur le même réseau que le serveur : `http://10.131.219.200:8000/api`.

Le serveur Django doit écouter sur toutes les interfaces avec
`python manage.py runserver 0.0.0.0:8000`. Le téléphone doit pouvoir joindre
`http://10.131.219.200:8000/api/health/` sur le réseau local. Si cette URL ne
répond pas, vérifiez que le backend est démarré, que le pare-feu autorise le
port 8000 et que l’adresse IP du serveur n’a pas changé. Redémarrez Expo après
avoir modifié `EXPO_PUBLIC_API_URL`.

Les notifications distantes nécessitent un development build ou une build EAS et un `EXPO_PUBLIC_EAS_PROJECT_ID`. Expo Go ne prend pas en charge toutes les fonctions de notifications distantes sur Android.

Commandes de contrôle :

```powershell
npm run typecheck
npx expo-doctor
npx expo export --platform android
```

## 3. Démarrer le portail administrateur

Depuis `admin-web` :

```powershell
Copy-Item .env.example .env.local
npm ci
npm run dev
```

Ouvrir `http://localhost:3000` et se connecter avec le superutilisateur Django. Le portail permet :

- d’examiner chaque document et de valider (avec confirmation du numéro Mobile Money), refuser ou suspendre un livreur ;
- de consulter les courses et les montants séparés ;
- de suspendre ou réactiver un utilisateur ;
- de traiter les signalements ;
- de rapprocher les paiements ;
- de gérer les zones, commissions et coordonnées du support.

Un livreur ne peut être validé que lorsque les cinq documents requis sont eux-mêmes validés et qu’un compte Mobile Money renseigné est confirmé par l’administrateur.

## Cycle d’une course

```text
en_attente → acceptee → paiement Mobile Money confirmé → en_route_retrait
           → arrive_retrait → confirmation du vendeur → colis_recupere
           → en_livraison → PIN valide + photo → livree
```

Une course en attente expire après 60 min ; un livreur non arrivé au retrait sous 45 min rend la course aux livreurs disponibles ; un désistement avant retrait republie la course. Un litige est clôturé par l’admin en `livree` (versement) ou `echouee` (remboursement). Après récupération, une annulation simple est interdite : le livreur doit déclarer un incident ou un échec. Une seule course active est autorisée par livreur.

## Tests

```powershell
.\wona-backend\.venv\Scripts\python.exe .\wona-backend\manage.py test --noinput
cd admin-web
npm run lint
npm test
cd ..
npm run typecheck
```

La suite backend compte 111 tests (2 tests de concurrence PostgreSQL sont ignorés sous SQLite local et s’exécutent en CI). Elle couvre l’usage unique du code OTP, le cloisonnement des rôles, le masquage des informations, l’acceptation atomique, le cycle strict, le PIN, l’annulation après retrait, les permissions administrateur, les documents privés, les paiements, les délais et la republication, la file de tâches, les notifications push, le stockage privé et la limite de taille des requêtes.

## Mise en production

Avant toute ouverture au public, suivre `docs/exploitation/checklist-mise-en-production.md`. En résumé : `SECRET_KEY` aléatoire, `DEBUG=False`, hôtes/CORS exacts, PostgreSQL et sauvegardes chiffrées, stockage R2 privé, passerelle SMS, Expo Push/EAS, `TACHES_BASE_DE_DONNEES=True` avec worker et tâches planifiées, `NUM_PROXIES` vérifié, API et portail en HTTPS, `check --deploy` vert et restauration testée.

Le workflow CI est dans `.github/workflows/ci.yml` (backend PostgreSQL, admin, mobile).

Les paiements Mobile Money passent par une interface de prestataire : seul le prestataire **simulé** est fourni (aucun argent réel déplacé, utilisable uniquement en test fermé avec `PAIEMENT_SIMULE_AUTORISE=True` et sans confirmation automatique hors debug). Un adaptateur réel (CinetPay ou autre) reste à brancher après ouverture du compte marchand et validation juridique (BCEAO).

Documentation associée :

- `docs/exploitation/guide-deploiement-production.md` ;
- `docs/exploitation/sauvegarde-et-restauration.md` ;
- `docs/exploitation/checklist-mise-en-production.md` ;
- `docs/exploitation/procedure-retour-arriere.md` ;
- `docs/juridique/` (brouillons CGU et politique de confidentialité, à faire valider par un juriste) ;
- `docs/audit/` (audit, décisions, backlog, rapports de lots).
