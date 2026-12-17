# Politique de confidentialité — BROUILLON

> **DOCUMENT DE TRAVAIL — NE PAS PUBLIER EN L'ÉTAT.**
> Trame à faire valider par un juriste togolais. Les durées de conservation, bases
> légales, transferts hors du Togo et la déclaration à l'IPDCP (loi n°2019-014 relative
> à la protection des données à caractère personnel) doivent être vérifiés et
> complétés. Ce texte ne constitue pas un avis juridique.

Dernière mise à jour du brouillon : 17/12/2026.

## 1. Responsable du traitement

[Raison sociale WONA, RCCM, NIF, adresse, contact du délégué/point de contact données
— à compléter]. Responsable : [à compléter].

## 2. Données collectées

| Catégorie | Exemples | Origine |
|---|---|---|
| Identification et contact | numéro de téléphone, nom, rôle (vendeur, livreur, administrateur) | utilisateur |
| Vérification d'identité des livreurs | pièce d'identité, permis, carte grise, photos du livreur et du véhicule, immatriculation | livreur, examinés par l'administrateur |
| Compte Mobile Money | opérateur (Mixx by Yas, Flooz), numéro, date de vérification | livreur |
| Courses et livraisons | adresses, zones, description du colis, nom et téléphone du destinataire, prix, statuts, historiques, signalements | vendeur, livreur, participants |
| Preuves de livraison | code PIN (haché), photo de preuve, accusés et horodatages | livreur, plateforme |
| Localisation | coordonnées choisies ou position au moment de l'acceptation / pendant une course active | application |
| Paiements | références de transaction, montants, statuts, écritures du grand livre | plateforme, prestataire de paiement |
| Notifications et technique | jeton push, plateforme de l'appareil, adresse IP, journaux d'audit et de sécurité | application, serveur |

Les données bancaires complètes ne sont pas stockées par WONA : les paiements Mobile
Money sont traités par le prestataire de paiement partenaire.

## 3. Finalités et bases légales

- Fournir le service : créer les comptes, publier et suivre les courses, mettre en
  relation vendeurs et livreurs, gérer les litiges (exécution du contrat).
- Sécuriser le service : authentification OTP, lutte contre la fraude et les abus,
  journalisation des actions administratives (intérêt légitime / obligations légales).
- Vérifier les livreurs : contrôle des pièces et du compte Mobile Money (exécution du
  contrat et obligations de vigilance applicables).
- Paiements et comptabilité : encaissement, versement, remboursement, conservation des
  pièces (exécution du contrat et obligations légales).
- Notifications : alertes de course, rappels et informations de service (exécution du
  contrat ; consentement ou possibilité de désactivation pour les notifications
  facultatives).
- Améliorer le service : statistiques agrégées, sans identification inutile.

Les bases légales définitives et les mentions d'information exactes sont à faire
confirmer par le juriste.

## 4. Destinataires et sous-traitants

Les données sont accessibles :

- aux participants d'une course pour ce qui les concerne (le vendeur ne voit pas les
  pièces KYC du livreur ; les coordonnées sont masquées avant acceptation) ;
- aux administrateurs WONA habilités ;
- aux prestataires techniques : hébergeur (Railway), stockage objet (Cloudflare R2),
  passerelle SMS, service de notifications Expo, prestataire de paiement Mobile Money,
  service de cartographie le cas échéant ;
- aux autorités lorsque la loi l'exige.

Les sous-traitants sont liés par des obligations contractuelles de confidentialité et
de sécurité. Les éventuels transferts hors du Togo (par exemple hébergement ou
services cloud) doivent être encadrés conformément à la loi n°2019-014 ; un juriste
doit vérifier ce point et les garanties appropriées.

## 5. Durées de conservation

À définir avec le juriste, notamment :

- compte actif : pendant la durée d'utilisation ;
- pièces KYC : durée nécessaire à la vérification et aux obligations légales, puis
  suppression ou archivage [durée à confirmer] ;
- courses, preuves et transactions : durée nécessaire aux litiges et à la comptabilité
  [durée à confirmer] ;
- journaux de sécurité : durée limitée [durée à confirmer] ;
- jetons push : jusqu'à la déconnexion ou la désactivation de l'appareil.

## 6. Sécurité

Mesures mises en œuvre : transport HTTPS, mots de passe et codes hachés, jetons
révocables, cloisonnement des rôles, pièces KYC stockées dans un espace privé et
servies par une vue authentifiée, photos/preuves par URL signée de courte durée,
journalisation des actions sensibles, sauvegardes chiffrées. Aucun système n'étant
infaillible, WONA invite à signaler toute anomalie à [contact — à compléter].

## 7. Droits des personnes

Dans les conditions prévues par la loi applicable, chaque personne peut demander
l'accès, la rectification, l'effacement, la limitation ou s'opposer au traitement de
ses données, et retirer son consentement lorsque celui-ci sert de base. Les demandes
peuvent être adressées à [contact — à compléter]. Une réclamation peut être introduite
auprès de l'IPDCP (Autorité de protection des données à caractère personnel du Togo)
selon les modalités légales.

## 8. Mineurs

Le service est destiné aux personnes majeures capables de contracter. Aucune donnée
n'est sciemment collectée auprès de mineurs ; tout compte suspecté appartenir à un
mineur pourra être suspendu.

## 9. Modifications

La politique peut être mise à jour ; la version en vigueur et sa date sont publiées
dans l'application et sur le site. Les changements substantiels font l'objet d'une
information préalable.
