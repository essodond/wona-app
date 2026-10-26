# WONA — Rapport d'audit (phase 1 : diagnostic)

Date : 26/10/2026 · Périmètre : dépôt `wona-app` (commit `9377144` + modifications locales non commitées de l'utilisateur, non touchées).
Méthode : 4 audits parallèles (fonctionnel, sécurité, architecture, prestataires/coûts) + contrôles exécutés par l'orchestrateur. Aucun code modifié.

Légende : **V** = vérifié (code lu ou commande exécutée) · **S** = supposé / non vérifié à l'exécution.

## 1. Stack réelle (V)

| Couche | Technologie | Preuve |
|---|---|---|
| Mobile | Expo SDK ~58.0.19, React Native 0.88, React 19.3, TypeScript 6 | `package.json` |
| Backend | Django 6.0.7, DRF 3.17.1, simplejwt 5.5.1, gunicorn, whitenoise | `wona-backend/requirements.txt`, venv |
| Base | SQLite en local ; PostgreSQL prévu via `DATABASE_URL` | `wona-backend/config/settings.py:99-105` |
| Admin | vinext 0.0.50 (expérimental) + Next 16.2.6, ciblant Cloudflare Workers / « Sites » OpenAI ; parle uniquement à l'API Django | `admin-web/package.json`, `.openai/hosting.json`, `worker/index.ts` |
| Hébergement prévu | Railway (Railpack, gunicorn 2 workers, migrate en pre-deploy) | `wona-backend/railway.json` |
| Build mobile | EAS (projectId présent, owner `essodonda`) | `app.json`, `eas.json` |
| CI | **Aucune** (`.github/workflows` absent) | — |

⚠️ Incohérence : `AGENTS.md` exige la doc Expo **v57.0.0**, le projet est en **SDK 58**. À aligner (décision D-16).

## 2. Contrôles exécutés (V)

| Commande | Résultat |
|---|---|
| `manage.py test accounts courses core vendeurs livreurs --noinput` | **20 tests OK** (47 s) |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py check --deploy` (DEBUG=False, variables factices) | 0 problème |
| `admin-web: npm test` | 3/3 OK (build + en-têtes) |
| `admin-web: npm run lint` | propre |
| `npx tsc --noEmit` (mobile) | exit 0 |
| `npx expo install --check` | à jour (à confirmer par `expo-doctor`, non lancé) |
| `npm audit --omit=dev` | mobile : 11 vulnérabilités (1 critique, outillage build) ; admin : 6 (1 critique `next`) |
| Secrets / fichiers sensibles suivis par git | aucun (`.env`, `db.sqlite3`, `media/` ignorés, historique propre) |

Non exécuté : `pip-audit`, tests dynamiques, build EAS, lancement sur appareil, tests sous PostgreSQL.

## 3. Synthèse

Le projet est **plus avancé qu'un prototype** : parcours OTP, documents livreur, validation admin, publication, acceptation atomique, cycle de statuts strict, PIN haché, messagerie, notation, notifications ; le mobile appelle l'API réelle (plus de données simulées sauf l'onboarding) et aucun écart de contrat mobile↔API n'a été trouvé sur les endpoints utilisés.

Mais il **n'est pas prêt pour la production** :
1. **Sécurité** : plusieurs chemins de prise de compte (OTP) et de fraude à la livraison (PIN) — verdict sécurité **BLOQUANT**.
2. **Modèle économique non implémenté** : aucun paiement réel, aucun numéro Mobile Money livreur, commission par défaut = 10 % (pas 300 FCFA), prix libre côté vendeur, paiement marqué « payé » sans preuve.
3. **Exploitation** : fichiers (KYC, preuves) sur disque éphémère Railway et non servis en production ; pas de file de tâches ; pas de CI ; pas de sauvegarde testée.
4. **Machine à états incomplète** : livreur bloqué après échec/litige, litige sans issue, pas d'expiration ni de réassignation.

## 4. Constats prioritaires (P0) — tous vérifiés

| # | Constat | Preuve | Impact |
|---|---|---|---|
| S1 | Le compteur d'essais OTP **ne fonctionne pas** : l'incrément est annulé par le rollback de `@transaction.atomic` quand l'exception est levée | `accounts/views.py:92-117` | Force brute OTP limitée seulement par IP |
| S2 | Throttling contournable via `X-Forwarded-For` (pas de `NUM_PROXIES`, cache LocMem par worker) ; IP d'audit falsifiables | `config/settings.py:124-149`, `core/utils.py:7-10` | Bombardement SMS, force brute OTP et admin |
| S3 | Aucun plafond de demandes OTP par numéro | `accounts/views.py:60-70` | Combiné à S1/S2 : prise de compte |
| S4 | `DEBUG` vaut `True` par défaut → OTP renvoyé dans la réponse, `/media/` (CNI) public si la variable est oubliée | `settings.py:19`, `accounts/views.py:81`, `config/urls.py` | Prise de compte, fuite de pièces d'identité |
| S5 | `OTP_TEST_CODE` accepté en production à la place d'une passerelle SMS | `settings.py:196-211` | Code unique ouvrant tous les comptes |
| S6 | PIN de livraison 4 chiffres, sans compteur d'échecs par course ; `code_pin_hash` exposé à l'admin | `courses/views.py:75`, `services.py:223`, `core/serializers.py:88` | Le livreur peut forcer la livraison |
| F1 | Prix fixé librement par le vendeur ; `prix_livraison_minimum` jamais appliqué ; `distance_estimee_km` écrite par le client | `courses/serializers.py:197-218` | Intégrité du prix et de la commission |
| F2 | Commission par défaut = `max(0, 10 %)`, et non 300 FCFA ; jamais encaissée | `core/models.py:94-111`, `services.py:55-64` | Modèle économique absent |
| F3 | Paiement « livraison » mis à `paye` automatiquement à la saisie du PIN, sans preuve | `services.py:236-238` | Comptabilité fausse |
| F4 | Livreur bloqué en `en_livraison` après `echec`/`litige`/annulation admin | `services.py`, `views.py:222-227` | Livreur inutilisable sans intervention en base |
| F5 | Aucun champ « numéro Mobile Money livreur », pas de méthode « Mixx » | `livreurs/models.py`, `courses/models.py:49-54` | Impossible de payer le livreur |
| O1 | Fichiers (KYC, photos, preuves) sur `FileSystemStorage` : disque Railway éphémère, non servis hors DEBUG | `settings.py:169-170`, `config/urls.py` | Perte de données, preuves inaccessibles |

## 5. Constats P1 / P2 (résumé)

**P1** : livreurs non validés lisant les courses en attente et la ligne « encaissement » (`courses/views.py:56-60`) · signalements créés sur des courses d'autrui, non atomiques, upload non validé (`views.py:327-348`) · uploads sans limite de taille ni vérification du contenu · modification de course sans recalcul des paiements · pas d'expiration des courses ni de délais · pas de réassignation après désistement · pas de notification aux livreurs à la publication · litige terminal sans résolution · push/SMS/Places synchrones dans 2 workers gunicorn · SMS en échec mais réponse 202 · documents d'identité du livreur (métadonnées) exposés au vendeur dans le sérialiseur de course · mobile : pas de timeout réseau, déconnexion sur simple coupure réseau (`AuthContext.tsx:26-29`), pas d'idempotence à la création · pagination mobile limitée à la 1ʳᵉ page.

**P2** : position GPS du livreur visible par le vendeur après la course · proxy Google Places sans quota par compte · admin : jetons en `sessionStorage`, CSP `unsafe-inline`, déconnexion sans révocation · serveur OSRM public utilisé (interdit en production commerciale) · pas de clé Google Maps Android (carte vide probable, S) · preuve photo optionnelle · pas de versioning d'API · erreurs 500 sur `DoesNotExist` · polling de 3 s · énumération des rôles · dépendances vulnérables.

**P3** : modèle et écran `Abonnement` morts (contradiction avec le modèle « commission par course ») · gabarits inutilisés dans l'admin (drizzle, `chatgpt-auth.ts`, `examples/`) · `MapPlaceholder` + `react-native-webview` morts · `mockData` résiduel.

## 6. Cartographie des fonctionnalités

| Fonctionnalité | État | Mobile ↔ API |
|---|---|---|
| OTP / inscription | Implémentée, **défectueuse** (S1-S5) | connecté |
| Choix de profil (vendeur/livreur, rôle figé) | Fonctionnelle (tests) | connecté |
| Documents livreur (5 pièces) | Implémentée ; re-upload après validation sans revalidation | connecté |
| Validation admin | Implémentée, testée | portail admin |
| Publication colis | Implémentée ; **prix non contrôlé** | connecté |
| Brouillon / dupliquer / modifier | Backend seul, orphelin | non appelé |
| Courses disponibles | Implémentée ; pas de zone ni de notification | connecté (polling) |
| Acceptation unique | Fonctionnelle (test + verrou ; pas de contrainte BD) | connecté |
| Cycle de statuts | Implémenté ; issues d'échec/litige incomplètes | connecté |
| PIN de livraison | Implémenté ; **vulnérable** (S6) ; destinataire jamais notifié | connecté |
| Preuve photo | Commencée (optionnelle ; non servie en production) | connecté |
| Messagerie | Implémentée non vérifiée | connecté |
| Notation | Implémentée non vérifiée | connecté |
| Incidents / litiges | Commencée (vendeur seulement ; pas de résolution) | partiel |
| Annulation | Implémentée (avant retrait) ; pas de pénalité | connecté |
| Notifications in-app | Implémentée non vérifiée | connecté |
| Push Expo | Implémentée non vérifiée (pas de lecture des reçus) | hook présent |
| Paiements / commission | **Absente** (simple suivi manuel) | affichage seulement |
| Revenus livreur | Défectueuse (montant brut) | connecté |
| Zones | Modèle seul, inutilisé | — |
| GPS | Position envoyée ; navigation externe/OSRM | partiel |
| Abonnement livreur | Absente (écran inatteignable) | — |
| Admin : zones, commissions, rapprochement | Implémenté non vérifié | portail |

## 7. Points conformes (V)

OTP haché à TTL 300 s · JWT 15 min avec rotation et liste noire · `select_for_update` sur l'acceptation · rôles appliqués côté serveur · coordonnées masquées avant acceptation · PIN haché · documents téléchargés via une vue authentifiée · en-têtes de production (HSTS, SSL, cookies) · SecureStore sur mobile natif · aucune clé Google dans le bundle mobile.
