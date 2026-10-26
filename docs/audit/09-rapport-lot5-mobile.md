# WONA — Rapport de preuves, lot 5 (application mobile)

Date : 26/10/2026 · Branche locale `securite/lot1-backend` · Commit préalable des modifications mobiles de l'utilisateur : `d1cbe5e` · Lot 5 **non commité**.
Référence : Expo SDK 58 (`package.json`). Documentation v58 d'`expo-image-picker` relue : l'usage de l'app est conforme, sans changement cassant.

## 1. Réalisé

| Domaine | Changement | Fichiers |
|---|---|---|
| Compatibilité API | Types `mixx`, `commission_wona`, `paiement_confirme_le`, transactions, montants. `livreur_detail` sans documents. Revenus nets. Appels `payment()` et `pay()`. Photo obligatoire dans `confirmDelivery`. | `src/types/api.ts`, `src/services/api.ts` |
| Paiement vendeur | Nouveau composant **`PaymentCard`**, affiché dès l'acceptation : prix, frais, total ; choix Mixx ou Flooz ; numéro ; clé d'idempotence stable pendant une tentative et renouvelée après un échec ou un changement de numéro ; « validez sur votre téléphone » avec relecture toutes les 5 s ; état payé, remboursé ou versé ; écran « Réessayer » si le chargement échoue. | `src/components/PaymentCard.tsx`, `VendeurSuiviScreen` |
| Publication | Retrait du choix Espèces/TMoney. Prix contrôlé entre 500 et 25 000 FCFA. Texte sur le paiement Mobile Money et la commission. | `VendeurPublierColisScreen` |
| Livreur, course active | Départ remplacé par « En attente du paiement du vendeur » tant que le paiement n'est pas confirmé. **Photo obligatoire.** **PIN à 6 chiffres** (4 acceptés pour les anciennes courses, 5 refusés). Montant net affiché. | `LivreurCourseActiveScreen` |
| Livreur, compte de paiement | Nouveau composant **`MobileMoneyCard`** (profil et inscription) : opérateur et numéro, état « vérifié » ou « en attente de vérification », avertissement avant tout changement. Le compte est obligatoire pour soumettre le dossier. | `src/components/MobileMoneyCard.tsx`, `LivreurProfilScreen`, `LivreurInscriptionDocumentsScreen` |
| Historiques | Libellés Mixx et Flooz. « Revenus nets ». Commissions tirées des statistiques du serveur. | `LivreurHistorique*` |
| Réseau | Délai de 20 s par requête, porté à 90 s pour les fichiers et le paiement. Erreur `NetworkError` dédiée. **Plus de déconnexion sur une coupure réseau ou une panne serveur** : le dernier profil connu est conservé, et la session n'est fermée que sur un refus 401/403. Lecture de toutes les pages des listes. Relecture de l'écran d'attente de validation : 3 s → 15 s. | `api.ts`, `AuthContext.tsx`, `storage.ts` |
| Backend | PIN généré sur 6 chiffres ; saisie acceptée sur 4 ou 6 chiffres. | `wona-backend/courses/views.py`, `serializers.py` |

## 2. Preuves d'exécution

| Commande | Résultat |
|---|---|
| `npx tsc --noEmit` (racine) | exit 0 |
| `npx expo export --platform android` | **Exported: dist**. Bundle Hermes de 3,2 Mo, exit 0 |
| `manage.py test --noinput` (après le passage du PIN à 6 chiffres) | **82 tests OK** |
| `manage.py test courses paiements` (après le PIN limité à 4 ou 6 chiffres) | **55 tests OK** |

## 3. Revue de code

Verdict initial : « changements requis », sans point bloquant. Ont été corrigés :
- **4 points majeurs** :
  - carte de paiement bloquée en chargement ;
  - délai trop court pour le paiement et la photo ;
  - échec d'écriture du cache qui déconnectait l'utilisateur ;
  - panne serveur qui déconnectait l'utilisateur.
- **Mineurs** :
  - nouvelle clé de paiement si l'opérateur ou le numéro change ;
  - textes après annulation ou versement ;
  - PIN limité à 4 ou 6 chiffres ;
  - commissions calculées par le serveur ;
  - carte Mobile Money (resynchronisation, bouton Annuler, double appui) ;
  - accessibilité des champs et des liens.

## 4. Non vérifié, points ouverts

- **Parcours réel sur téléphone ou émulateur : non vérifié.** `adb` est absent et aucun appareil n'est connecté. À faire sur une build de développement Android avec le backend local et le prestataire simulé : publier, accepter, payer, partir, remettre le colis, saisir le PIN avec la photo, puis vérifier le versement.
- Les bornes de prix (500 / 25 000) et la commission (300) sont écrites en dur dans l'app. Le serveur fait foi : à exposer par l'API si l'admin les modifie.
- Le montant net affiché au livreur est recalculé dans l'app (prix − commission). Il est cohérent avec le serveur aujourd'hui.
- Une transaction restée « en attente » longtemps n'affiche pas encore de message pour contacter le support.
- La clé d'idempotence repose sur `Math.random` combiné à l'horodatage. Cela suffit grâce à l'unicité imposée par le serveur. `expo-crypto` serait un ajout de dépendance.
- Hors de ce lot :
  - navigation externe Google Maps / Waze ;
  - retrait du serveur OSRM public et de `react-native-webview` ;
  - clé Google Maps Android ;
  - builds EAS (accord requis : dépense possible et envoi externe).
- **D-16** : `AGENTS.md` cite toujours la doc Expo v57 alors que le projet est en SDK 58. Sa modification attend votre accord.

## 5. Conséquence pour le déploiement

Le backend des lots 1 et 2 et l'app du lot 5 doivent être **déployés ensemble**. Les versions précédentes de l'app ne savent pas payer une course. Avant tout pilote réel :
- un essai sur téléphone ;
- un prestataire réel ou simulé configuré ;
- l'avis juridique, pour l'argent réel.
