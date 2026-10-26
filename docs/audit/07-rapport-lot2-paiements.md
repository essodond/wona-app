# WONA — Rapport de preuves, lot 2 (prix, commission, paiements)

Date : 26/10/2026 · Périmètre : `wona-backend/` · Branche locale `securite/lot1-backend` · **non commité**.
Décisions appliquées : D-01 à D-04 (registre). Plan : `06-plan-lot2-paiements.md`.

## 1. Ce qui a été construit

| ID | Réalisation | Fichiers |
|---|---|---|
| L2.1 | Prix fixé par le vendeur, mais **borné par le serveur entre 500 et 25 000 FCFA** (paramétrable). La distance est recalculée par le serveur (vol d'oiseau majoré de 30 %) et n'est plus acceptée du client. | `courses/serializers.py`, `core/models.py` |
| L2.2 | **Commission fixe de 300 FCFA**, figée sur chaque course (`commission_wona`). Les paramètres refusent une commission supérieure ou égale au prix minimum. La méthode « espèces » est retirée : les anciennes valeurs envoyées par l'application sont ramenées à Mobile Money. | `courses/services.py`, `core/serializers.py` |
| L2.3 | Compte Mobile Money du livreur (opérateur et numéro). Tout changement **suspend les versements** jusqu'à une nouvelle vérification. L'admin ne valide que le numéro qu'il confirme (protection contre un changement de dernière minute). Chaque changement est journalisé (ancien et nouveau compte). | `livreurs/*`, `core/views.py` |
| L2.4 | `TransactionPaiement` : paiement du vendeur, versement au livreur, remboursement au vendeur. Les contraintes en base interdisent **deux opérations en cours ou deux opérations confirmées** du même type pour une course. Clé d'idempotence unique. | `paiements/models.py` |
| L2.5 | **Grand livre en partie double, en écriture seule** : modification et suppression bloquées sur l'objet, sur les requêtes groupées et dans l'admin. Chaque opération est équilibrée. Le solde des fonds d'une course est contrôlé avant toute sortie. | `paiements/models.py`, `services.py` |
| L2.6 | Interface `PrestatairePaiement` et **prestataire simulé**, dont l'état est stocké en base (fonctionne avec plusieurs workers). Chaque ordre est identifié par sa référence marchand. | `paiements/prestataires/` |
| L2.7 | Webhook `POST /api/paiements/notifications/<prestataire>/` : signature HMAC comparée en temps constant. **Une notification ne confirme jamais rien : l'état est toujours relu chez le prestataire.** Les notifications rejouées sont acquittées sans effet. Rien n'est stocké pour une requête non signée. | `paiements/views.py` |
| L2.8 | **Départ du livreur impossible sans paiement confirmé.** Versement automatique de prix − 300 après la livraison. Remboursement automatique après une annulation, y compris si le paiement est confirmé après l'annulation. Le paiement n'est plus marqué « payé » automatiquement. | `courses/services.py`, `courses/views.py` |
| L2.9 | **Photo de preuve obligatoire.** Option `PIN_SMS_DESTINATAIRE` (désactivée par défaut, SMS envoyé après le commit). | `courses/*` |
| L2.10 | Admin : issue d'un litige (verser ou rembourser, une seule fois), liste des transactions, relecture chez le prestataire, relance d'un versement ou d'un remboursement **échoué de façon confirmée**, simulation en pilote, **rapprochement** (soldes et anomalies). Le passage manuel à « payé » est interdit pour le prix et la commission. | `core/views.py` |
| L2.11 | Revenus du livreur affichés **en net** (`montant_livraisons`), avec `montant_brut` et `commissions_wona`. | `courses/views.py` |

Endpoints ajoutés :
- `GET/POST /api/courses/{id}/paiement/` (montants, état ; paiement par le vendeur) ;
- `POST /api/paiements/notifications/simule/` ;
- `/api/administration/transactions/` (`synchroniser`, `relancer`, `simuler`) ;
- `/api/administration/rapprochement/` ;
- `/api/administration/courses/{id}/resoudre_litige/` ;
- `/api/administration/livreurs/{id}/valider_mobile_money/`.

Exemple pour 2 000 FCFA (frais de 3 %, valeur provisoire) : le vendeur paie **2 060**, le livreur reçoit **1 700**, Wona garde **300**.

## 2. Preuves d'exécution

| Commande (depuis `wona-backend`) | Résultat |
|---|---|
| `.venv\Scripts\python.exe manage.py test --noinput` | **82 tests, OK** (45 après le lot 1, 37 ajoutés) |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py check --deploy` (production, simulé autorisé, secret fort, sans confirmation automatique) | 0 problème |
| `migrate` sur une **copie** de la base locale | Les 8 migrations s'appliquent. 7 courses : commission reprise, paramètres passés à 0 % / 300 / 500 / 25 000 |
| Retour arrière sur la copie (`migrate paiements zero`, `courses 0003`, …) | Toutes les migrations se défont sans erreur |

Couverture des tests de paiement (`paiements/tests.py`) :
- prix hors bornes ;
- commission figée ;
- espèces ramenées à Mobile Money ;
- montants affichés ;
- paiement réservé au vendeur ;
- retour mobile insuffisant ;
- double appui et clés multiples ;
- refus puis nouvel essai ;
- expiration ;
- montant incohérent ;
- confirmation sans montant ;
- délai dépassé chez le prestataire ;
- notification falsifiée, rejouée ou tardive, référence inconnue ;
- versement, puis absence de second versement ;
- compte non vérifié, puis relance ;
- livreur sans compte ;
- versement refusé, puis relance ;
- remboursement, refus, puis relance ;
- paiement confirmé après annulation ;
- litige tranché une seule fois ;
- passage manuel interdit ;
- rapprochement ;
- grand livre immuable ;
- changement de numéro ;
- PIN par SMS ;
- simulation par l'admin ;
- garde-fous de configuration.

## 3. Revues indépendantes et corrections

**Revue de code** : verdict initial « changements requis ». Corrigé :
- livraison acquise mais erreur renvoyée si le livreur n'a pas de compte (bloquant) : le versement est maintenant tracé en échec et relançable ;
- transaction bloquée en `initiee` ;
- indicateur de rapprochement faux ;
- contrôle de solde trop faible ;
- remboursement non relançable ;
- SMS envoyé dans la transaction ;
- état du simulateur non partagé entre workers.

**Contre-audit sécurité** : verdict initial « acceptable en bac à sable, bloquant pour de l'argent réel ». Corrigé :
- **E1** : un délai dépassé n'est plus traité comme un échec, l'opération reste en attente et est retrouvée par sa référence marchand. Cela supprime le risque de double débit ou de double versement.
- **E2** : une confirmation sans montant ni devise est refusée.
- **M1** : la modification du prix se fait sous verrou.
- **M2** : l'admin confirme le numéro qu'il voit, et les changements sont journalisés.
- **M3** : aucune requête non signée n'est stockée.
- **M4** : simulé en production seulement avec un secret d'au moins 32 caractères et sans confirmation automatique.
- **M5** : relance des remboursements possible.
- **F1** : numéro masqué sauf ses 2 derniers chiffres.
- **F3** : une référence inconnue n'est plus marquée « traitée ».
- **F4** : les doublons simultanés sont gérés.
- **F5** : comme le point bloquant de la revue de code.

Ces corrections n'ont pas été relues une seconde fois par les agents de revue. Elles sont couvertes par les tests listés plus haut.

## 4. Limites et points ouverts

| Sujet | Statut |
|---|---|
| **Application mobile incompatible avec ce backend** : pas d'écran de paiement (le départ est donc bloqué), photo pas toujours envoyée, `mixx` inconnu des libellés. | **Ne pas déployer le lot 2 avant le lot 5 (mobile).** |
| Prestataire réel (CinetPay ou autre) | Non branché. Il faut un compte marchand et des clés de test. L'adaptateur devra respecter le contrat (référence marchand, montant et devise obligatoires) et faire l'objet d'un audit. |
| Juridique (BCEAO) | Fonds détenus pendant la course : **aucun argent réel avant un avis juridique**. |
| Frais du prestataire | 3 % provisoire, à remplacer par la grille contractuelle. La comptabilité des frais reste simplifiée (frais retenus à la source, frais de transfert non enregistrés). À reprendre avec le vrai prestataire. |
| D-06, décisions à prendre | Frais non remboursés au vendeur en cas d'annulation (choix actuel) ; annulation tardive par le vendeur (le livreur ne touche rien après déplacement) ; statut final d'une course après décision sur litige (elle reste « litige »). |
| Courses en cours au déploiement | Les courses acceptées et non payées seront bloquées avant le départ. Il faut une bascule à un moment sans course active. |
| Concurrence réelle | Testée sous SQLite seulement (verrous sans effet). Des tests PostgreSQL sont à ajouter en CI (lot 3). |
| Validation du numéro par le portail admin | `valider` ne vérifie le numéro que si l'admin envoie `numero_mobile_money`. Le portail `admin-web` actuel ne l'envoie pas : il faut une mise à jour au lot 6, ou utiliser `valider_mobile_money`. |
| Double validation admin au-delà d'un seuil | Non implémentée (recommandée pour de l'argent réel). |

## 5. Accords requis

- Commit du lot 2 sur la branche locale.
- Toute ouverture de compte ou utilisation de clés chez un prestataire réel.
- Tout déploiement (à faire seulement avec le lot 5).
