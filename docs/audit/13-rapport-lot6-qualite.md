# WONA — Rapport de preuves, lot 6 (qualité, nettoyage, finitions)

Date : 17/12/2026 · Branche `securite/lot1-backend` · Travaux non commités avant le
commit final de ce lot.

## 1. Réalisé

### Backend et règles métier

| Sujet | Réalisation | Fichiers |
|---|---|---|
| D-06 — issue d'un litige | `resoudre_litige` clôture désormais la course : `livree` si le livreur est payé (avec `livree_le` et `date_livraison`), `echouee` si le vendeur est remboursé. Libération du livreur, historique de statut, notification des deux parties, journalisation de la décision. Nouveau statut terminal `echouee`. | `core/views.py`, `courses/models.py`, `courses/migrations/0006_alter_course_statut.py` |
| Remboursement après échec | Le remboursement peut être relancé sur une course `echouee` ; un litige ne peut être tranché qu'une fois. Frais du prestataire non remboursés, aucune indemnité livreur (règle validée). | `paiements/services.py`, `paiements/tests.py` |
| Abonnement mort retiré | Suppression du modèle `Abonnement`, de l'admin et de la migration associée. | `livreurs/models.py`, `livreurs/admin.py`, `livreurs/migrations/0006_delete_abonnement.py` |
| CI | Réparation du workflow : `name`, déclencheurs `on:`, `services` replacé sous `jobs.backend`. | `.github/workflows/ci.yml` |

### Portail admin

| Sujet | Réalisation | Fichiers |
|---|---|---|
| Déconnexion | Appel à `/auth/deconnexion/` avec le jeton de rafraîchissement pour le révoquer, puis nettoyage local garanti même si le serveur est injoignable. | `admin-web/app/AdminDashboard.tsx` |
| CSP | Politique resserrée, `connect-src` limité à l'origine API issue de `NEXT_PUBLIC_WONA_API_URL`, `object-src 'none'`, `frame-ancestors 'none'`. | `admin-web/next.config.mjs`, `admin-web/tests/rendered-html.test.mjs` |
| Validation livreur | Le portail affiche le compte Mobile Money du livreur et son état de vérification ; la validation demande confirmation du numéro et l'envoie (`numero_mobile_money`) pour que le backend le marque vérifié. Libellé `echouee` ajouté. | `admin-web/app/AdminDashboard.tsx` |
| Nettoyage | Suppression de drizzle, `chatgpt-auth`, `db/`, `examples/`, configurations et dépendances associées ; `package-lock.json` mis à jour. | `admin-web/*` |

### Mobile

| Sujet | Réalisation | Fichiers |
|---|---|---|
| L5.4 | Navigation externe Google Maps / Waze via `Linking` ; écran de course simplifié (carte de destination, confirmation/modification du point, retour à la course) ; suppression d'OSRM public, du suivi GPS continu, de `MapPlaceholder`, de `react-native-webview` et du routage. | `src/screens/livreur/LivreurNavigationScreen.tsx`, `src/services/locationResolver.ts`, `src/components/LocationPickerModal.tsx`, `package.json` |
| L5.5 | En production, l'application lève une erreur si `EXPO_PUBLIC_API_URL` est absente. | `src/services/api.ts` |
| Statut `echouee` | Type API, statuts terminaux, progression et icônes d'historique mis à jour. | `src/types/api.ts`, `src/utils/format.ts`, `src/screens/livreur/LivreurHistoriqueRevenusScreen.tsx` |
| Nettoyage | Suppression de l'écran et de la route `LivreurAbonnement`, de `mockData` ; onboarding enrichi (étapes en ligne, visuel Mobile Money). | `src/navigation/*`, `src/screens/onboarding/OnboardingScreen.tsx` |
| D-16 | `AGENTS.md` pointe vers la documentation Expo v58. | `AGENTS.md` |

### Documentation

- Guide de déploiement, sauvegarde/restauration, checklist de mise en production et
  procédure de retour arrière dans `docs/exploitation/`.
- Brouillons de CGU et de politique de confidentialité dans `docs/juridique/`
  (marqués à valider par un juriste).
- Mise à jour du README, du backlog et du registre des décisions.

## 2. Preuves d'exécution

| Commande | Résultat |
|---|---|
| `.venv/Scripts/python.exe manage.py test --noinput` (depuis `wona-backend`) | **111 tests OK**, 2 ignorés (concurrence PostgreSQL sous SQLite) |
| `manage.py makemigrations --check --dry-run` | `No changes detected` |
| `manage.py check --deploy --fail-level WARNING` (env de production factice) | 0 problème |
| `npm run lint` dans `admin-web` | OK |
| `npm test` dans `admin-web` | build OK, 3/3 tests |
| `npx tsc --noEmit` et `npx expo export --platform android` | OK |

## 3. Points non vérifiés et actions restantes côté propriétaire

- **Parcours sur appareil Android réel** : non réalisé (pas d'appareil/`adb`). À faire
  avec une build EAS (publication, acceptation, paiement simulé, retrait, PIN + photo,
  versement, ouverture Google Maps/Waze).
- **Builds EAS et publication stores** : soumis à comptes et éventuelles dépenses.
- **Comptes et services externes** : Cloudflare R2, passerelle SMS, Railway
  production/préproduction, moniteur de disponibilité, clé Google Places.
- **Prestataire Mobile Money réel** : non branché ; seul le prestataire simulé existe.
- **Validation juridique** des CGU, de la politique de confidentialité, du statut des
  livreurs, de la détention des fonds (BCEAO) et de la déclaration IPDCP.
- **CI sur GitHub** : à vérifier après le premier push.
- **Test réel de sauvegarde/restauration** en préproduction.
