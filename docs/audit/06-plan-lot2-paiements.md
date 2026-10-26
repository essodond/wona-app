# WONA — Plan du lot 2 : prix, commission et paiements (proposition)

Décisions sources : D-01 à D-04 (registre, 26/10/2026). Statut : **en attente de validation**.

## 1. Parcours cible

1. Le vendeur publie une course. Le prix est contrôlé par le serveur : entre 500 et 25 000 FCFA.
2. Un livreur accepte la course. Le vendeur reçoit alors « Payer pour lancer la course ». Montant à payer = prix + frais du prestataire.
3. Le vendeur valide la demande de paiement sur son téléphone (Mixx ou Flooz). Le prestataire notifie WONA.
4. WONA ne considère le paiement comme confirmé qu'après une **vérification auprès de l'API du prestataire**. Le retour du mobile ne suffit jamais. Une notification signée ou relue est obligatoire.
5. Le livreur ne peut démarrer (« en route vers le retrait ») qu'une fois le paiement confirmé.
6. Livraison confirmée par PIN, avec photo obligatoire. WONA ordonne alors le **versement de (prix − 300 FCFA)** vers le numéro Mobile Money du livreur.
7. Annulation avant le retrait du colis : remboursement au vendeur, selon les capacités du prestataire (à confirmer). Échec ou litige : l'argent reste bloqué jusqu'à la décision de l'administrateur.

## 2. Exemple chiffré (frais à confirmer)

| | Montant |
|---|---|
| Prix fixé par le vendeur | 2 000 |
| Frais d'encaissement (environ 3 %) et de transfert, refacturés au vendeur | ≈ 60 + transfert (inconnu) |
| **Payé par le vendeur** | ≈ 2 060 + frais de transfert |
| Versé au livreur | 1 700 |
| **Commission WONA nette** | **300** |

## 3. Contenu technique

| ID | Tâche |
|---|---|
| L2.1 | Prix encadré côté serveur (minimum et maximum paramétrables). `distance_estimee_km` n'est plus fournie par le client. |
| L2.2 | Commission de 300 FCFA fixe, historisée sur chaque course. La méthode « espèces » est retirée et la méthode `mixx` ajoutée. |
| L2.3 | Profil de paiement du livreur : opérateur et numéro Mobile Money, saisis à l'inscription. Une modification met les versements en attente de vérification. |
| L2.4 | Nouveau modèle `TransactionPaiement` (encaissement, versement, remboursement), avec états `initiee`, `en_attente`, `confirmee`, `echouee`, `annulee`, `remboursee`. Il comporte une clé d'idempotence unique et une référence prestataire unique. |
| L2.5 | **Grand livre en écriture seule** : chaque mouvement est inscrit sans jamais être modifié ni supprimé. Le solde d'une course est contrôlé à chaque étape. |
| L2.6 | Interface `PrestatairePaiement` (initier, vérifier, verser, rembourser, valider une notification), avec un **prestataire simulé** pour les tests. Le connecteur réel (CinetPay ou autre) sera branché quand les clés de test seront disponibles. |
| L2.7 | Endpoint webhook : vérification de la signature, tolérance aux notifications rejouées, retardées ou désordonnées (idempotence), journal brut immuable. |
| L2.8 | Blocage du démarrage de la course sans paiement confirmé. Versement déclenché à la livraison. Plus aucun passage automatique à « payé » sans preuve. |
| L2.9 | Photo de preuve obligatoire à la livraison. Option `PIN_SMS_DESTINATAIRE` (désactivée par défaut). |
| L2.10 | Issue des litiges par l'administrateur (versement au livreur ou remboursement), journalisée. Rapprochement des paiements dans l'admin. |
| L2.11 | Revenus du livreur affichés en net. |
| L2.12 | Tests : paiement réussi, refusé, expiré ; notification falsifiée, rejouée ou désordonnée ; double clic ; commission prélevée une seule fois ; versement en échec puis relance. |

**Contrat d'API** : il sera figé et documenté avant le développement mobile du lot 5. Les écrans mobiles concernés (bouton « Payer », numéro Mobile Money du livreur, photo obligatoire) seront modifiés au lot 5, une fois vos modifications mobiles en cours commitées.

## 4. Points de vigilance (non bloquants pour le développement)

- **Juridique** : WONA détient les fonds sur son compte marchand pendant la course, de l'acceptation à la livraison. C'est le schéma le plus sensible au regard de l'instruction BCEAO 001-01-2024. **Aucun paiement réel avant un avis juridique.** Le développement et les tests en bac à sable sont possibles.
- **Prestataire** : un compte marchand est nécessaire (RCCM/NIF probables). CinetPay est le seul prestataire avec une API de transfert documentée vers Mixx (T-Money) et Flooz au Togo. À contacter pour connaître les frais de transfert, le remboursement, le délai de reversement et les clés de test.
- **Trésorerie** : si le solde marchand ne peut pas financer un versement (délai de reversement du prestataire), le versement au livreur est différé. Il faudra mettre en place un suivi des versements et des relances.

## 5. Ce qui exigera votre accord pendant le lot

- Migrations : nouvelles tables (additives) ; retrait de la méthode « espèces » (les données existantes seront converties).
- Toute création de compte ou utilisation de clés chez un prestataire réel.
- Commit (branche locale) à la fin du lot.
