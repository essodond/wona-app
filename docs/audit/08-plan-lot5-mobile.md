# WONA — Plan du lot 5 : application mobile (proposition)

Objectif : rendre l'application compatible avec le backend des lots 1 et 2, puis la fiabiliser sur le réseau de Lomé.
Préalable : **vos modifications mobiles en cours sont commitées** (34 fichiers non commités au 26/10/2026). Aucun fichier de `src/` n'est modifié avant.
Référence technique : Expo SDK 58 (`package.json`). La documentation v58 des modules concernés sera lue avant chaque modification. D-16 reste ouverte : `AGENTS.md` cite encore la v57.

## A. Compatibilité avec le nouveau backend (bloquant pour tout déploiement)

| ID | Écran / fichier | Changement |
|---|---|---|
| L5.A1 | `src/types/api.ts`, `src/services/api.ts` | Types `mixx`, `commission_wona`, `paiement_confirme_le`, transactions, montants. `livreur_detail` allégé. Nouveaux appels `deliveryApi.payment()` et `deliveryApi.pay()`. Revenus nets. |
| L5.A2 | `VendeurSuiviScreen` | Bloc **« Payer la course »** affiché dès l'acceptation : prix, frais, total, choix Mixx ou Flooz, numéro. Clé d'idempotence générée une seule fois par tentative. État « en attente de validation sur votre téléphone » avec relecture toutes les 5 secondes, puis « payé ». |
| L5.A3 | `LivreurCourseActiveScreen` | Statut « en attente du paiement du vendeur » : bouton de départ désactivé tant que `paiement_confirme_le` est vide. **Photo de preuve obligatoire** avant la validation du PIN. Rappel du montant net (prix − 300). |
| L5.A4 | Profil livreur et inscription | Saisie du **compte Mobile Money** (opérateur et numéro), avec l'état « vérifié » ou « en attente de vérification Wona ». Avertissement : changer de numéro suspend les versements. |
| L5.A5 | `VendeurPublierColisScreen` | Retrait du choix Espèces / TMoney. Mention « paiement Mobile Money via Wona après acceptation ». Contrôle du prix entre 500 et 25 000 FCFA avant envoi. |
| L5.A6 | Historiques | Libellés `mixx` et `flooz`. Montants nets ; détail commission et versement. |

## B. Fiabilité réseau (L5.1 – L5.3)

- `apiRequest` :
  - timeout de 20 s avec `AbortController` ;
  - erreur réseau typée (« Pas de connexion ») ;
  - **aucune déconnexion sur une simple coupure réseau** (`AuthContext`) : la session n'est effacée que si le serveur refuse le jeton.
- L'échec du rafraîchissement de session est transmis au contexte, avec retour propre à l'écran de connexion.
- Clé d'idempotence et protection contre le double appui sur la publication et le paiement.
- Lecture de toutes les pages de résultats. Rafraîchissement automatique : 3 s portées à 15 s sur l'attente de validation, 10 s ailleurs.

## C. PIN à 6 chiffres (D-04)

- **Backend** : génération sur 6 chiffres ; les 4 chiffres restent acceptés pour les courses existantes.
- **Mobile** : saisie sur 6 chiffres.

## D. Hors de ce lot (proposé ensuite)

- Navigation externe Google Maps / Waze.
- Retrait du serveur OSRM public, de `MapPlaceholder` et de `react-native-webview`.
- Clé Google Maps Android.
- Builds EAS de prévisualisation. Une build EAS est une **dépense possible et un envoi externe : accord requis**.

## Vérifications prévues

- `npm run typecheck`.
- Tests backend (PIN à 6 chiffres).
- Revue de code.
- `npx expo export --platform android` (build locale, sans envoi).
- Parcours complet sur un appareil Android ou un émulateur, avec le backend local et le prestataire simulé, si un appareil est disponible. **Sinon, ce parcours restera non vérifié.**
