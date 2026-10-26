# WONA — Budget et rentabilité (estimation du 26/10/2026)

Taux utilisés : 1 USD = 586,04 FCFA (BCEAO, 23/10/2026) · 1 EUR = 655,957 FCFA.

Légende des sources :
- **[C]** : confirmé par une source officielle.
- **[E]** : estimation ou source secondaire.
- **[?]** : à demander au prestataire.

Les sources détaillées figurent dans le rapport de recherche résumé en fin de document.

## 1. Coûts ponctuels

| Poste | Montant | Statut |
|---|---|---|
| Compte Google Play | 25 USD ≈ 14 650 FCFA | [C] |
| Apple Developer (si iOS) | 99 USD/an ≈ 58 020 FCFA/an | [C] |
| Domaine .com (Cloudflare, prix coûtant) | ≈ 6 000 à 7 000 FCFA/an | [E] |
| Domaine .tg | 6 000 à 10 000 FCFA (donnée 2016) | [?] |
| Ouverture compte marchand (PayGate) | gratuite | [C] |
| Ouverture compte marchand (autres prestataires) | — | [?] |
| Avis juridique (BCEAO, IPDCP, CGU) | — | [?], à chiffrer avec un cabinet |
| Développement restant | interne (Claude Code) ; temps humain de recette et de pilote | — |

## 2. Coûts mensuels fixes (pilote)

| Poste | Bas | Haut | Statut |
|---|---|---|---|
| Railway (API + PostgreSQL + volume) | Hobby 5 USD + usage ≈ 6 000 | Pro 20 USD + usage ≈ 23 000 | [C] tarifs, usage [E] |
| Préproduction | 0 (à la demande) | ≈ 6 000 | [E] |
| Stockage R2 (< 10 Go) | 0 | ≈ 1 000 | [C] |
| Admin sur Cloudflare Pages | 0 | 0 | [C] |
| Push Expo | 0 | 0 | [C] |
| EAS (builds) | 0 (offre Free) | 19 USD ≈ 11 100 | [C] |
| Google Places (≤ 10 000 requêtes/mois gratuites) | 0 | variable | [C] |
| Apple, rapporté au mois | 0 (Android seul) | ≈ 4 840 | [C] |
| **Total technique** | **≈ 6 000 FCFA** | **≈ 46 000 FCFA** | |
| Support et opérations (1 personne à temps partiel) | — | — | [?] à fixer par le propriétaire |

## 3. Coûts variables

| Poste | Hypothèse | Statut |
|---|---|---|
| SMS OTP, agrégateur local | 50 à 100 FCFA par SMS | [E], à confirmer |
| SMS OTP, Twilio | ≈ 290 FCFA par SMS | [C] |
| SMS PIN au destinataire (si D-04 retenue) | 1 SMS par course | [E] |
| Encaissement Mobile Money, PayGate | Flooz 2,5 % ; T-Money/Mixx 3 % | [C] |
| Encaissement, autres agrégateurs | 1,5 à 3 % | [E] |
| Versement vers le livreur (option B) | Togo inconnu ; référence FedaPay Bénin : 150 FCFA jusqu'à 10 000 FCFA | [?] |

## 4. Marge par course

Prix moyen **inconnu** : on teste 1 000 et 1 500 FCFA. Commission de 300 FCFA.

**Option A**, paiement direct au livreur et commission facturée chaque semaine via PayGate à 3 % :
- frais de paiement de la commission ≈ 9 FCFA ;
- SMS PIN au destinataire (si retenu) ≈ 75 FCFA ;
- **marge brute ≈ 216 FCFA par course** avec le SMS PIN, **≈ 291 FCFA** sans ;
- à cela s'ajoute un risque d'impayés de commission, à provisionner (par exemple 5 %, soit environ 15 FCFA).

**Option B**, encaissement de tout le prix par l'agrégateur puis versement :
- prix 1 000 FCFA : 300 − 30 (3 %) − 150 (versement, référence Bénin) − 75 (SMS) = **≈ 45 FCFA** ;
- prix 1 500 FCFA : 300 − 45 − 150 − 75 = **≈ 30 FCFA**.

L'option B n'est viable que si les frais de versement au Togo sont nettement plus bas que la référence béninoise. La commission devrait alors être revue à la hausse.

## 5. Seuil de rentabilité (option A, sans SMS PIN, marge ≈ 280 FCFA après provision)

| Charges fixes mensuelles | Courses par mois nécessaires | Courses par jour |
|---|---|---|
| 6 000 (technique minimale) | 22 | ~1 |
| 46 000 (technique haute) | 165 | ~6 |
| 46 000 + 100 000 de support [hypothèse] | 522 | ~17 |
| 46 000 + 250 000 de support et marketing [hypothèse] | 1 058 | ~35 |

## 6. Scénarios de résultat mensuel (option A, charges de 46 000 FCFA, hors support)

| Volume mensuel | Marge (280 FCFA par course) | Coût OTP (2 SMS par utilisateur actif, 75 FCFA) [E] | Résultat |
|---|---|---|---|
| 300 courses, 60 utilisateurs | 84 000 | 9 000 | **≈ +29 000** |
| 1 500 courses, 200 utilisateurs | 420 000 | 30 000 | **≈ +344 000** |
| 6 000 courses, 600 utilisateurs | 1 680 000 | 90 000 | **≈ +1 444 000** (passage à Railway Pro inclus dans les 46 000) |

Ces chiffres excluent les salaires, la communication et les impôts. Ils ne valent que si les hypothèses de prix et de SMS se confirment.

## 7. Trésorerie et risques

- **Option A** : aucun fonds de tiers détenu. Le risque se limite aux commissions impayées, à plafonner en bloquant le livreur au-delà d'un montant dû.
- **Option B** : WONA avance les frais et détient temporairement des fonds. Cela crée un risque réglementaire et un risque de rétrofacturation, et exige un rapprochement quotidien.
- **SMS** : principal coût variable incertain. Les abus (bombardement d'OTP, aujourd'hui possible, voir S2 et S3) peuvent le faire exploser : la correction est un prérequis budgétaire.
- **Google Places** : à plafonner (quota par compte et plafond de facturation Google Cloud).

## 8. À obtenir pour fiabiliser ce budget

1. Prix réels du marché des livraisons de proximité à Lomé.
2. Devis d'un fournisseur SMS local et enregistrement d'un Sender ID.
3. Grilles CinetPay, FedaPay et PayGate pour le Togo, frais de versement compris.
4. Coût d'un avis juridique et de la déclaration IPDCP.
5. Coût du support et des opérations.
