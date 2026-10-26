# WONA — Registre des décisions (26/10/2026)

Statut : D-01 à D-04 **validées le 26/10/2026** par le propriétaire ; les autres restent à valider. Urgence : 🔴 bloque le lancement · 🟠 avant le pilote · 🟢 après.

## D-01 🔴 Flux de paiement et encaissement de la commission

> **DÉCISION (26/10/2026)** : option **B**. Le vendeur paie via WONA en Mobile Money uniquement (espèces interdites), **avant la course** (à l'acceptation). WONA conserve 300 FCFA et reverse le solde au livreur **après la livraison confirmée par PIN**. Les frais du prestataire sont **ajoutés au montant payé par le vendeur**. Aucun portefeuille utilisateur. Réserves : les fonds restent sur le compte marchand WONA pendant la course, ce qui impose un avis juridique BCEAO avant tout paiement réel ; un compte marchand chez un prestataire avec API de transfert est nécessaire (CinetPay pressenti).

**Problème** : le modèle visé (« le vendeur paie, le livreur reçoit directement sur Mixx, WONA prélève 300 FCFA ») suppose un partage automatique des fonds.
**Constat de recherche** : aucun agrégateur opérant au Togo ne documente de *split payment* natif. Le seul flux proche documenté est encaissement → solde marchand WONA → API de transfert (CinetPay, éventuellement FedaPay/Gozem). Dans ce cas, **les fonds transitent par WONA**, ce qui peut relever de la transmission de fonds pour compte de tiers (instruction BCEAO n°001-01-2024). C'est une **hypothèse juridique**, à faire valider.

| Option | Description | Avantages | Inconvénients / risques |
|---|---|---|---|
| **A. Paiement direct + commission facturée au livreur** | Le vendeur paie le livreur en direct (Mixx/Flooz de personne à personne ou en espèces). WONA facture 300 FCFA par course livrée au livreur et encaisse ce relevé chaque semaine via un lien de paiement marchand (agrégateur). Le livreur est bloqué au-delà d'un plafond d'impayés. | Aucun fonds de tiers détenu ; frais de paiement seulement sur la commission (environ 3 % × 300 ≈ 9 FCFA) ; implémentable rapidement | Risque d'impayés de commission ; litiges de paiement entre vendeur et livreur hors plateforme ; preuve de paiement déclarative |
| B. Encaissement par l'agrégateur + versement au livreur | Le vendeur paie WONA via l'agrégateur, qui reverse au livreur par API (prix − commission). | Commission garantie ; traçabilité complète | Statut réglementaire à clarifier (avis juridique ou BCEAO) ; frais d'encaissement (2,5 à 3 %) + frais de versement (non publiés au Togo) ; trésorerie ; webhooks, rapprochement et grand livre à développer (charge de travail élevée) |
| C. Prestataire agréé détenteur des fonds | Variante de B où le prestataire agréé détient contractuellement les fonds et exécute les versements. | Conforme si le contrat le prévoit | Dépend d'une négociation, rien de confirmé |

**Recommandation** : **A pour le pilote**, et préparer B ou C en parallèle (contacts prestataires et avis juridique). Le modèle de données à construire (transactions, grand livre en écriture seule, idempotence) sert dans les deux cas.
**Coût initial** : A ≈ développement uniquement ; B : ouverture de compte agréée et dossier (RCCM/NIF), plus un développement important.

## D-02 🔴 Montant et assiette de la commission

> **DÉCISION** : 300 FCFA fixes par course livrée, paramétrables.

Code actuel : `max(commission_fixe=0, 10 %)`. Options : 300 FCFA fixes · pourcentage · fixe avec plancher. **Recommandation** : 300 FCFA fixes (pourcentage 0, fixe 300), paramétrable, et historisés sur chaque course. À confirmer face au prix moyen d'une course à Lomé, qui n'est pas connu (voir le budget).

## D-03 🔴 Qui fixe le prix de livraison ?

> **DÉCISION** : le vendeur propose le prix. Minimum 500 FCFA, maximum 25 000 FCFA (proposition retenue), tous deux paramétrables.

Aujourd'hui, le vendeur saisit un prix libre. Options : grille WONA par zone ou distance calculée côté serveur · prix libre avec plancher et plafond · négociation. **Recommandation** : prix proposé par le vendeur, encadré par un minimum et un maximum serveur par zone, et distance recalculée côté serveur (ne plus faire confiance au client).

## D-04 🔴 Mécanisme de confirmation de réception

> **DÉCISION** : les deux canaux du PIN sont conservés (SMS au destinataire activable, et transmission par le vendeur). Photo de preuve **obligatoire**. PIN à 6 chiffres au lot 5.

Le PIN existe (4 chiffres, sans limite d'essais). **Recommandation** : PIN à 6 chiffres, 5 essais par course puis passage en litige, envoi du PIN par SMS au destinataire (coût : 1 SMS par course) plutôt que par le vendeur, et photo de preuve obligatoire.

## D-05 🟠 Délais, expiration, désistement

Aucun délai n'existe aujourd'hui. Valeurs à décider :
- expiration d'une course en attente : proposé 60 min ;
- délai d'arrivée au retrait : proposé 45 min ;
- en cas de désistement du livreur, la course est republiée automatiquement au lieu d'être close.

Ces délais nécessitent une **file de tâches** (D-10).

## D-06 🟠 Échecs, retours, litiges, remboursements

> **Questions ouvertes par le lot 2** : (1) frais du prestataire remboursés ou non au vendeur lors d'une annulation (actuellement : non) ; (2) indemnité du livreur si le vendeur annule après son arrivée au retrait (actuellement : aucune) ; (3) statut final d'une course après décision de litige (actuellement : reste « litige »).

À définir :
- statut « retour au vendeur » ;
- frais de retour (qui paie ?) ;
- issue d'un litige : clôture « livrée » ou « échouée » par l'admin, plus remboursement ;
- pénalités d'annulation tardive.

**Recommandation** : clôture par l'admin, avec une décision journalisée.

## D-07 🟠 Vérification et suspension des livreurs

Le processus de 5 pièces avec validation admin existe. À décider :
- revalidation obligatoire si une pièce ou l'immatriculation change (aujourd'hui non) ;
- vérification en personne au pilote ;
- motifs de suspension et procédure.

## D-08 🔴 OTP / SMS

Passerelle SMS à choisir : agrégateur local (50 à 100 FCFA estimés, **non confirmé**) ou Twilio (0,4946 USD ≈ 290 FCFA, confirmé).
**Recommandation** : agrégateur local ou opérateur, avec Twilio en secours. Supprimer `OTP_TEST_CODE` en production.

## D-09 🔴 Stockage des fichiers et données personnelles

Le disque Railway est éphémère. **Recommandation** : stockage objet privé (Cloudflare R2, gratuit jusqu'à 10 Go), URL signées courtes, rétention des pièces KYC définie. Une déclaration à l'**IPDCP** (loi n°2019-014) est probablement requise ; à confirmer avec un juriste.

## D-10 🟠 Tâches asynchrones

Les SMS, notifications push, expirations et reçus Expo sont aujourd'hui synchrones. **Recommandation** : une file de tâches qui utilise PostgreSQL (Django-Q2 ou `django-tasks`), pour éviter d'ajouter un service Redis au départ.

## D-11 🟠 Hébergement

Options : Railway (configuration existante), Render, Hetzner/DigitalOcean (VPS, moins cher mais plus d'exploitation).
**Recommandation** : rester sur Railway Hobby puis Pro, avec PostgreSQL managé, sauvegardes activées et restauration testée, et un environnement de préproduction séparé.

## D-12 🟢 GPS et cartographie

- Le GPS en continu n'est pas nécessaire : conserver la position au moment de l'acceptation et la navigation externe (liens Google Maps ou Waze).
- Retirer le serveur OSRM public, interdit en usage commercial : utiliser une distance à vol d'oiseau majorée ou un OSRM auto-hébergé.
- Ne plus exposer la position du livreur après la fin de la course.

## D-13 🟠 Portail administrateur

vinext est expérimental et lié aux plateformes Sites/Cloudflare. Options :
- le garder, en le déployant sur Cloudflare Pages (gratuit) ;
- le migrer vers Vite ou Next standard ;
- s'appuyer sur l'admin Django.

**Recommandation** : le garder pour le pilote (il fonctionne et ses tests passent), supprimer les gabarits inutilisés, et planifier une migration ensuite.

## D-14 🟢 Abonnement livreur

Le modèle et l'écran existent mais sont inutilisés, et ils contredisent le modèle « commission par course ». **Recommandation** : les supprimer, ou les masquer jusqu'à une décision.

## D-15 🟠 Juridique

À préparer : CGU, politique de confidentialité, contrat livreur (statut indépendant), contrat avec le prestataire de paiement, déclaration IPDCP. **À valider par un juriste togolais**, rien ne doit être présenté comme acquis.

## D-16 🔴 Version d'Expo de référence

`AGENTS.md` cite la v57 alors que le projet est en SDK 58. **Recommandation** : mettre à jour `AGENTS.md` vers la v58 (modification de fichier d'instructions, donc accord requis).

## D-17 🟠 Lancement

**Recommandation** : un pilote fermé de 4 à 6 semaines à Lomé, avec 10 à 20 vendeurs et 10 à 15 livreurs vérifiés en personne.

Indicateurs à suivre :
- taux d'acceptation en moins de 15 minutes ;
- taux de livraisons réussies ;
- délai moyen ;
- litiges pour 100 courses ;
- taux d'impayés de commission ;
- taux de réception des OTP.

Pour le Play Store, un compte personnel exige 12 testeurs pendant 14 jours : prévoir un compte organisation ou ce délai.

## Questions ouvertes au propriétaire

1. Prix moyen visé pour une course à Lomé (FCFA) ?
2. Validez-vous l'option A (paiement direct + commission facturée) pour le pilote ?
3. Statut juridique de WONA (société immatriculée ? RCCM / NIF) ? C'est une condition pour ouvrir un compte marchand.
4. Le montant à encaisser à la livraison (contre-remboursement) est-il dans le périmètre du lancement ? Si oui, qui le reverse au vendeur, et quand ?
5. Budget mensuel acceptable pour le SMS ?
6. Abonnement livreur : abandon ?
