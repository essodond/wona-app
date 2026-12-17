# WONA — Backlog priorisé et plan d'exécution (26/10/2026)

Statut au 17/12/2026 : **lots 1 à 6 terminés et commités** (branche `securite/lot1-backend`) :
- lot 1 : `05-rapport-lot1-securite.md` ;
- lot 2 : `07-rapport-lot2-paiements.md` ;
- lot 3 : `11-rapport-lot3-exploitation.md` ;
- lot 4 : `12-rapport-lot4-service.md` ;
- lot 5 : `09-rapport-lot5-mobile.md` ;
- lot 6 : `13-rapport-lot6-qualite.md`.

**111 tests backend OK** (2 ignorés : concurrence PostgreSQL non exécutable sous SQLite local), `check --deploy` OK, lint et tests admin OK, `tsc` et export Android OK. Restent des actions **externes** côté propriétaire : comptes/bucket R2, passerelle SMS, déploiement Railway et préproduction, CI sur GitHub, builds EAS et test sur appareil réel, prestataire Mobile Money réel, validation juridique et test réel de restauration. Voir `docs/exploitation/checklist-mise-en-production.md`.

Les identifiants entre parenthèses renvoient au rapport d'audit (S = sécurité, F = fonctionnel, O = opérations) et au registre des décisions (D-xx).

## Lot 1 — P0 Sécurité backend ✅ terminé (L1.10 : réassociation de jeton push non traitée, risque faible accepté)
Aucune décision métier requise. Agent : backend-developer. Contrôles : QA et sécurité.

| ID | Tâche | Test d'acceptation |
|---|---|---|
| L1.1 | Compteur d'essais OTP persistant : écrire l'échec hors du rollback (S1) | Un test vérifie qu'après 5 codes faux, le 6ᵉ essai est refusé même avec le bon code |
| L1.2 | Plafond de demandes OTP par numéro (3/15 min, 10/jour) et throttle par numéro (S3) | Test : 4ᵉ demande en moins de 15 min → 429 |
| L1.3 | `NUM_PROXIES` configurable ; IP d'audit tirée du dernier proxy de confiance ; cache partagé en base de données (S2) | Test : un XFF falsifié ne réinitialise pas la limite |
| L1.4 | `DEBUG` à `False` par défaut ; refus de démarrer si `DEBUG=True` est détecté sur Railway ; `OTP_TEST_CODE` interdit hors DEBUG (S4, S5) | `check --deploy` passe ; un test de configuration vérifie le refus |
| L1.5 | PIN à 6 chiffres, 5 échecs par course puis litige et notification du vendeur ; retrait de `code_pin_hash` des sérialiseurs admin (S6) | Tests sur le compteur et le passage en litige |
| L1.6 | Restreindre `GET /courses/` aux livreurs validés ; masquer les paiements et l'historique aux non-participants (M1) | Test : un livreur non validé reçoit une liste vide |
| L1.7 | Signalements : vérifier la participation avant l'enregistrement, opération atomique, validation des fichiers et throttle (M2) | Test : un non-participant reçoit 403 et aucun objet n'est créé |
| L1.8 | Validation commune des uploads (taille, contenu réel, nom de fichier aléatoire) (M3) | Tests d'upload refusé |
| L1.9 | Ne plus exposer les documents du livreur ni sa position hors course active (M4) | Test sur le sérialiseur |
| L1.10 | Corrections mineures : énumération des rôles, transition vendeur vers `acceptee`, jeton push, 404 au lieu de 500, `prix_min` invalide | Tests unitaires |

## Lot 2 — P0 Intégrité métier ✅ terminé (voir plan 06 et rapport 07)
Dépend de D-02, D-03, D-04 et D-06 (partiellement). Agents : backend-developer, puis mobile-developer.

| ID | Tâche | Test d'acceptation |
|---|---|---|
| L2.1 | Remettre le livreur disponible dans la même transaction pour toute sortie d'un état actif ; contrainte unique partielle « une course active par livreur » (F4) | Tests sur échec, litige et annulation admin ; migration vérifiée sous PostgreSQL |
| L2.2 | Prix encadré côté serveur (minimum et maximum par zone, distance recalculée) (F1, D-03) | Test : un prix sous le minimum renvoie 400 |
| L2.3 | Commission historisée sur chaque course, paramètres 300 FCFA fixes ; paiements recalculés à chaque modification (F2, M6) | Tests sur le calcul et la modification |
| L2.4 | Le paiement n'est plus marqué « payé » automatiquement ; statut « déclaré payé » par le vendeur et confirmé par le livreur (F3, D-01-A) | Tests de transitions de paiement |
| L2.5 | Profil de paiement du livreur (opérateur Mixx ou Flooz, numéro) ; méthode `mixx` (F5) | Tests API et écran mobile |
| L2.6 | Issue des litiges : clôture par l'admin, journalisée (D-06) | Tests admin |
| L2.7 | Revenus du livreur calculés en net | Test sur les statistiques |

## Lot 3 — P0 Exploitation ✅ code terminé (comptes et déploiement restant côté propriétaire)
Dépend de D-09 et D-11. Voir `11-rapport-lot3-exploitation.md`.

| ID | Tâche |
|---|---|
| L3.1 | Stockage objet privé R2 via `django-storages` (ajout de dépendance), URL signées, migration des fichiers existants |
| L3.2 | CI GitHub Actions : tests sous PostgreSQL, `tsc`, lint de l'admin, `check --deploy` |
| L3.3 | Préproduction Railway et variables documentées dans `.env.example` |
| L3.4 | Sauvegardes PostgreSQL et **restauration testée** ; procédure de retour arrière |
| L3.5 | Point de santé `/api/health/` (existant) avec alertes de disponibilité |

## Lot 4 — P1 Fonctionnement du service ✅ code terminé (passerelle SMS réelle restant à choisir)
Dépend de D-05, D-08 et D-10. L4.6 (facturation séparée de la commission) n'est pas retenue : la commission est prélevée sur le paiement de la course (D-01-B). Voir `12-rapport-lot4-service.md`.

| ID | Tâche |
|---|---|
| L4.1 | File de tâches PostgreSQL : SMS, push (lots de 100, lecture des reçus, désactivation des jetons morts) |
| L4.2 | Expiration des courses en attente ; republication après désistement du livreur ; délais |
| L4.3 | Notification push aux livreurs disponibles à chaque nouvelle publication |
| L4.4 | Intégration d'une vraie passerelle SMS (prestataire à choisir) ; erreur renvoyée si l'envoi échoue |
| L4.5 | PIN envoyé par SMS au destinataire ; preuve photo obligatoire (D-04) |
| L4.6 | Facturation hebdomadaire de la commission au livreur, avec lien de paiement agrégateur et blocage au-delà d'un plafond (D-01-A). Intégration agrégateur : vérification du statut par API et webhook signé, avec idempotence |

## Lot 5 — P1/P2 Mobile ✅ code terminé (L5.7 builds EAS et essai appareil restant côté propriétaire)
Agent : mobile-developer. Lire d'abord la doc Expo de la version retenue (D-16).

| ID | Tâche |
|---|---|
| L5.1 | Timeout et `AbortController` ; erreurs réseau typées ; ne plus déconnecter l'utilisateur sur une erreur réseau ; propager l'échec du rafraîchissement de session |
| L5.2 | Clé d'idempotence à la création de course ; anti double appui |
| L5.3 | Pagination ; polling réduit (aucun intervalle sous 10 s) |
| L5.4 | Navigation externe Google Maps / Waze ; retrait d'OSRM public, de `MapPlaceholder` et de `react-native-webview` ; clé Google Maps Android ou carte statique |
| L5.5 | URL d'API obligatoire dans les builds de production |
| L5.6 | Écrans paiement livreur, statut « payé », commission due |
| L5.7 | Builds EAS preview, tests sur appareils Android (petit et grand écran) |

## Lot 6 — P2/P3 Qualité et nettoyage ✅ terminé (voir `13-rapport-lot6-qualite.md`)
- Admin : révocation du jeton à la déconnexion ; CSP resserrée ; suppression de drizzle, `chatgpt-auth` et `examples` ; confirmation du numéro Mobile Money à la validation d'un livreur.
- Fichier de dépendances admin mis à jour ; `npm audit` ciblé non relancé intégralement.
- Versioning `/api/v1/` en place.
- Suppression de l'abonnement, de `mockData` mort, de `MapPlaceholder`, d'OSRM et de `react-native-webview`.
- Issue des litiges D-06 : clôture `livree` ou `echouee`, remboursement relançable.
- CI réparée (déclencheurs et services PostgreSQL).
- Documentation finale : `docs/exploitation/` (déploiement, sauvegarde/restauration, checklist, retour arrière) et `docs/juridique/` (brouillons CGU et confidentialité, à faire valider par un juriste).

## Ordre et parallélisme
1. **Lot 1** dès validation (backend seul).
2. **Lots 2 et 3** en parallèle après les décisions (fichiers distincts : backend / infra).
3. **Lot 4**, puis **lot 5** (le mobile dépend des contrats d'API figés aux lots 2 et 4).
4. **Lot 6**, recette globale, puis pilote.

Après chaque lot : tests, revue de code, contrôle de sécurité, mise à jour de ce fichier.

## Actions qui exigeront votre accord explicite
- Toute dépense : Railway Pro, R2 au-delà du niveau gratuit, SMS, comptes de stores, EAS payant.
- Ajout de dépendances : `django-storages`, file de tâches.
- Migrations sur une base de production.
- Changements d'authentification et de permissions (lots 1.1 à 1.6) : approbation du lot avant le début.
- Tout déploiement, `git push`, build ou soumission EAS.
- Modification de `AGENTS.md`.

## Accords obtenus le 17/12/2026

Le propriétaire a validé : le périmètre « code restant complet » (lots 3, 4, 6 et finitions mobiles), les règles de service par défaut (D-05, D-06), l'ajout des deux dépendances (`django-storages[s3]` et file de tâches PostgreSQL), et le commit/push sur la branche `securite/lot1-backend` (dépôt public accepté).
