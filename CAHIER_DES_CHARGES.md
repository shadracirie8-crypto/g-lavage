# Cahier des charges — Application de gestion de lavage auto

**Version :** 1.0 — **Date :** 7 décembre 2026  
**Statut :** Document de cadrage initial

## 1. Présentation du projet

Le projet consiste à créer une application de gestion destinée aux lavages automobiles manuels, stations de lavage et petites ou moyennes entreprises. Elle doit permettre de gérer les opérations quotidiennes, les clients, les prestations, la facturation, la caisse, les recettes et dépenses, le personnel et les commissions des laveurs.

L’application doit rester utilisable sans connexion Internet. Les données sont conservées sur l’appareil et les opérations de base (enregistrement d’un lavage, calcul du montant, reçu, caisse et rapports) ne doivent pas dépendre d’un serveur distant.

## 2. Objectifs

- Enregistrer rapidement chaque véhicule et les services effectués.
- Produire une facture ou un reçu cohérent à chaque vente.
- Enregistrer séparément la commission due à chaque laveur et suivre son paiement.
- Suivre les entrées et sorties de caisse et calculer les recettes, dépenses et bénéfices.
- Donner au gérant une vue journalière et mensuelle de l’activité.
- Contrôler les accès selon le rôle du personnel.
- Protéger les données et permettre leur sauvegarde et leur restauration.
- Fonctionner hors ligne, avec synchronisation facultative si une version connectée est ajoutée ultérieurement.

## 3. Utilisateurs et rôles

### 3.1 Gérant / administrateur

Accès complet : configuration de l’établissement, utilisateurs, services et tarifs, consultations financières, gestion des commissions, clôtures, sauvegardes et corrections autorisées.

### 3.2 Caissier / réceptionniste

Enregistre les lavages, encaisse les paiements, édite les reçus et consulte les opérations nécessaires à son poste. Les permissions de remboursement, modification après paiement et consultation des bénéfices sont configurables par le gérant.

### 3.3 Laveur

Peut être enregistré comme employé bénéficiaire d’une commission. En option, un compte de connexion limité lui permet de consulter ses propres lavages, commissions acquises et paiements, sans consulter la caisse globale ni les données des autres laveurs.

### 3.4 Autres employés

Le gérant peut créer des rôles ou comptes supplémentaires et choisir les droits associés. Les actions sensibles doivent être attribuées explicitement.

## 4. Périmètre fonctionnel

### 4.1 Paramétrage initial

- Nom commercial, adresse, téléphone et informations à afficher sur les reçus. Le logo est facultatif ; s’il est renseigné, il apparaît sur le reçu.
- Devise, format de date et paramètres régionaux configurables.
- Création des comptes, rôles et autorisations.
- Création des catégories de services, services, tarifs et éventuelles options.
- Paramètres de numérotation des tickets/factures et du reçu (format, pied de page).
- Sur chaque lavage, sélection du laveur puis saisie manuelle du montant de sa commission.

### 4.2 Catalogue des services

Chaque service comprend au minimum : nom, catégorie, prix, état actif/inactif et description facultative. Exemples : lavage extérieur, lavage intérieur, lavage complet, aspiration, moteur, tapis, lustrage ou autres prestations définies par l’établissement.

Les prix peuvent être modifiés par un utilisateur autorisé. Une modification de tarif ne doit pas changer le prix des ventes déjà enregistrées. La suppression définitive d’un service déjà utilisé est interdite ; il peut être désactivé.

### 4.3 Enregistrement d’un lavage

Le parcours de vente doit être rapide et adapté à un téléphone ou une tablette :

1. Créer une vente et obtenir un numéro unique.
2. Saisir ou sélectionner le véhicule (immatriculation facultative, marque/modèle facultatifs) et le client (nom/téléphone facultatifs).
3. Ajouter un ou plusieurs services, quantités et éventuelles remises autorisées.
4. Sélectionner le laveur affecté et saisir le montant de sa commission.
5. Vérifier le prix du service, la commission déduite en interne et le montant net revenant à l’établissement.
6. Choisir le moyen de paiement et saisir le montant payé.
7. Enregistrer la vente, la recette de caisse et les commissions à payer, puis produire le reçu.

Le système doit empêcher les totaux incohérents, signaler les champs obligatoires manquants et demander une confirmation avant l’enregistrement final si le montant payé ne correspond pas au montant dû. Les paiements partiels et les soldes dus sont pris en charge ou, si cette fonction est exclue du MVP, explicitement désactivés et signalés.

### 4.4 Commissions des laveurs

- Une commission est liée à une vente, à la prestation sélectionnée et au laveur choisi.
- Le caissier saisit manuellement le montant de la commission avant validation.
- Le montant de commission est déduit en interne du prix du service pour calculer le montant net revenant à l’établissement.
- Exemple : service à 5 000, commission à 400 ; le client paie 5 000, 400 sont réservés au laveur et le net de l’établissement est 4 600 avant les autres dépenses.
- Le montant de commission et le net calculé sont enregistrés dans la vente ; une modification ultérieure du tarif ne change pas l’historique.
- Une vente associe le laveur sélectionné au service. L’attribution à plusieurs laveurs et la répartition de commission ne sont pas retenues à ce stade et devront être décidées avant leur implémentation.
- Les commissions acquises sont suivies séparément des montants déjà versés aux employés.
- Un paiement de commission enregistre le laveur, le montant, la date, la période ou les ventes concernées, le moyen de paiement, l’utilisateur ayant validé et une référence facultative.
- L’application affiche les commissions acquises, déjà payées et encore dues par laveur et par période.
- Une avance ou un paiement partiel doit réduire le solde dû sans perdre le détail des opérations.
- Une commission ne peut pas être marquée payée sans créer l’écriture correspondante de sortie de caisse.

**Règle du reçu :** le reçu client affiche le nom du ou des laveurs, mais ne montre jamais le montant, le taux ou le détail de leurs commissions. Ces informations restent accessibles dans l’espace de gestion réservé aux personnes autorisées.

### 4.5 Reçus et factures

Le reçu doit contenir au minimum :

- nom et coordonnées de l’établissement ;
- logo de l’établissement s’il a été fourni ;
- numéro unique, date et heure ;
- nom du client et informations du véhicule si renseignés ;
- liste des services, quantités et prix ;
- remise éventuelle, total, montant payé, solde éventuel et moyen de paiement ;
- nom du ou des laveurs affectés ;
- utilisateur ayant enregistré la vente, si souhaité ;
- message de pied de page configurable.

Le reçu ne doit contenir aucune information de commission. Il doit pouvoir être consulté à l’écran, imprimé (imprimante compatible) et partagé/exporté en PDF si l’appareil le permet. La vente doit rester enregistrée même si l’impression échoue. Une réimpression est possible et doit être identifiée comme duplicata si nécessaire.

### 4.6 Caisse et mouvements financiers

- Enregistrer automatiquement les recettes des ventes payées.
- Enregistrer les dépenses avec montant, catégorie, date, motif, justificatif facultatif et employé responsable.
- Enregistrer automatiquement les paiements de commissions comme sorties de caisse.
- Enregistrer d’autres mouvements : apport, retrait, correction ou transfert, selon les autorisations.
- Distinguer les moyens de paiement (espèces, transfert, carte ou moyens configurés) et leurs soldes.
- Calculer le solde théorique et permettre au gérant de saisir le solde compté à la clôture.
- Afficher les écarts entre le solde théorique et le comptage, avec justification obligatoire en cas d’écart.
- Empêcher la suppression silencieuse d’une écriture validée ; toute annulation ou correction laisse une trace et crée les écritures inverses nécessaires.

### 4.7 Rapports et indicateurs

Les tableaux de bord et rapports sont filtrables par date, période, utilisateur, service et laveur selon les droits :

- chiffre d’affaires brut, remises et recettes encaissées ;
- nombre de lavages et répartition par service ;
- dépenses et paiements de commissions ;
- commissions acquises, payées et restant dues par laveur ;
- bénéfice estimé sur la période ;
- recettes et sorties par moyen de paiement ;
- état et écarts de caisse ;
- comparaison jour/mois et export ou impression.

**Définition à retenir pour le bénéfice :** bénéfice estimé = chiffre d’affaires reconnu − dépenses d’exploitation − commissions acquises. Les paiements de commissions sont des sorties de trésorerie mais ne doivent pas être déduits une seconde fois du bénéfice lorsqu’elles ont déjà été comptabilisées comme commission acquise. Le tableau de bord doit distinguer bénéfice estimé et solde de caisse.

### 4.8 Clients et véhicules

Le client et le véhicule peuvent être enregistrés sans bloquer une vente. Si les informations sont disponibles, l’application conserve l’historique des visites et prestations par client et par véhicule. Recherche par nom, téléphone ou immatriculation.

### 4.9 Utilisateurs, audit et corrections

- Comptes protégés par un code PIN ou mot de passe adapté à l’appareil.
- Accès selon les rôles et verrouillage automatique facultatif.
- Journal des actions sensibles : création/modification/annulation d’une vente, remise, dépense, paiement de commission, ouverture/clôture de caisse, changement de tarif et restauration.
- Enregistrer l’auteur et l’heure de chaque action.
- Les ventes validées ne sont pas effacées directement. Une annulation exige un motif et les droits adéquats ; elle conserve l’historique et corrige les rapports et la caisse.

## 5. Fonctionnement hors ligne et données

- Les fonctions principales doivent marcher sans réseau après installation et configuration initiale.
- Les écritures sont persistées localement avant de confirmer la réussite à l’utilisateur.
- Les identifiants de vente et de mouvement restent uniques, même sans connexion.
- Les données ne doivent pas dépendre d’un service distant pour être consultées sur l’appareil.
- Une sauvegarde manuelle locale (fichier exportable) et une restauration guidée sont requises pour la première version.
- Une sauvegarde automatique locale périodique est souhaitable, avec rappel de sauvegarde et indication de la date de dernière sauvegarde.
- Si plusieurs appareils doivent être utilisés ensemble, prévoir une synchronisation ultérieure avec résolution des conflits et gestion des doublons. Le périmètre MVP suppose un appareil principal, sauf décision contraire.
- Toute synchronisation future doit préserver les données hors ligne, éviter les pertes et garder un journal d’erreurs.

## 6. Exigences non fonctionnelles

- Interface en français, lisible et utilisable sur mobile/tablette, avec boutons adaptés à un usage rapide au comptoir.
- Démarrage et enregistrement d’une vente en quelques étapes, avec retour clair après chaque action.
- Devise, date, numérotation et coordonnées personnalisables.
- Cohérence des calculs monétaires : arrondi défini, montants stockés sans erreurs de précision et règles d’arrondi visibles.
- Confidentialité : limiter l’accès aux données financières et aux commissions par rôle.
- Robustesse : fermeture inattendue ou redémarrage ne doit pas effacer une vente déjà confirmée.
- Les opérations doivent être consultables et recherchables sans réseau.
- Les exports et impressions doivent être lisibles et comporter les informations de l’établissement.

## 7. Règles de gestion essentielles

1. Une vente validée reçoit un identifiant unique et un horodatage.
2. Le montant de vente est calculé à partir des lignes de service, quantités et remises autorisées.
3. Toute commission est rattachée à un laveur et à une vente ; elle est distincte de l’encaissement.
4. Le reçu client affiche les noms des laveurs, jamais leurs commissions.
5. Les montants historiques restent figés même si le catalogue ou les règles changent.
6. Un paiement de commission réduit le dû et génère une sortie de caisse dans la même opération logique.
7. Les corrections financières laissent une trace et requièrent les droits adéquats.
8. Une vente annulée reste consultable et est exclue des totaux actifs après contrepassation.
9. Le chiffre d’affaires, le bénéfice et la trésorerie sont des indicateurs distincts.
10. Les rapports sont calculés à partir des opérations enregistrées, pas de valeurs modifiables manuellement.

## 8. Parcours types

### Parcours A — Vente avec commission

Le caissier sélectionne « Lavage complet » à 5 000, choisit le laveur (par exemple, Moussa), saisit une commission de 400, choisit le moyen de paiement et valide. L’application enregistre le montant client de 5 000, la commission due de 400 et le net de 4 600 revenant à l’établissement. Le reçu affiche le service, le montant payé de 5 000, le moyen de paiement et « Laveur : Moussa », sans montant de commission.

### Parcours B — Paiement des commissions

Le gérant consulte le solde dû de chaque laveur, sélectionne les commissions à régler ou saisit un paiement partiel, choisit le moyen de paiement et confirme. L’application enregistre le règlement, réduit le solde dû, crée la sortie de caisse et conserve l’historique.

### Parcours C — Clôture journalière

Le gérant consulte les recettes, dépenses, paiements de commissions et solde théorique, compte la caisse réelle, saisit le résultat et explique tout écart. La clôture est horodatée et conservée.

## 9. Périmètre proposé pour la première version (MVP)

### Inclus

- Paramétrage de l’établissement, devise et comptes avec rôles de base.
- Catalogue de services et tarifs.
- Enregistrement de ventes avec un ou plusieurs services et laveurs.
- Commission saisie manuellement à chaque lavage, déduite du prix pour calculer le net de l’établissement, suivi du dû et paiements partiels.
- Reçu imprimable/partageable, sans détail de commission.
- Recettes, dépenses, mouvements de caisse et clôture simple.
- Rapports journaliers et mensuels, commissions par laveur et bénéfice estimé.
- Fonctionnement hors ligne sur un appareil principal.
- Sauvegarde et restauration locales.

### À décider ou à reporter

- Synchronisation multi-appareils et gestion de plusieurs succursales.
- Gestion avancée de stock de produits et pièces.
- Comptabilité complète, taxes/fiscalité et facturation réglementaire propre à un pays.
- Paiement en ligne, SMS/WhatsApp automatique et fidélité client.
- Gestion de dettes clients, abonnements, rendez-vous ou flotte d’entreprise.
- Impression Bluetooth spécifique selon les modèles d’imprimante disponibles.

## 10. Critères d’acceptation

- Une vente peut être créée, retrouvée et reçue en mode avion.
- Pour un service de 5 000 avec une commission de 400, le client paie 5 000, le reçu n’affiche pas la commission, le net de l’établissement est 4 600 avant les autres dépenses, et le solde dû au laveur est suivi séparément.
- Le reçu affiche le nom du laveur et n’affiche aucune commission, y compris après réimpression/export.
- Le rapport des commissions montre correctement acquis, payé et reste dû pour chaque laveur.
- Le paiement total ou partiel d’une commission crée une seule sortie de caisse correspondante et ne double-compte pas le bénéfice.
- Les recettes, dépenses, commissions acquises, paiements de commissions, bénéfice estimé et solde de caisse sont présentés séparément et rapprochables.
- Une vente validée ou annulée garde une trace de l’auteur, de l’heure et du motif de correction.
- Les données sauvegardées peuvent être restaurées sur l’appareil cible sans perte des historiques.
- Les rôles empêchent un utilisateur non autorisé de consulter ou modifier les fonctions financières protégées.

## 11. Données principales à gérer

- Établissement et paramètres.
- Utilisateur, rôle et permissions.
- Employé/laveur.
- Client et véhicule.
- Catégorie et service.
- Vente, lignes de vente, paiements et reçu.
- Commission due et règlement de commission.
- Dépense et mouvement de caisse.
- Ouverture/clôture de caisse.
- Journal d’audit et sauvegarde.

## 12. Questions à trancher avant la conception technique

1. Dans quel pays l’application sera-t-elle utilisée et quelle devise doit être sélectionnée par défaut ?
2. L’application cible-t-elle Android, iPhone/iPad, ordinateur ou une application web installable ? Quel appareil sera le principal ?
3. Un seul appareil travaillera-t-il hors ligne, ou plusieurs appareils devront-ils partager les ventes et la caisse ?
4. Un lavage peut-il être partagé entre plusieurs laveurs ? Comment répartir la commission ?
6. Faut-il gérer les paiements clients partiels ou à crédit ?
7. Quel format de reçu et quelle imprimante sont envisagés (Bluetooth, USB, imprimante A4, PDF) ?
8. Le gérant doit-il pouvoir modifier une commission après validation, et selon quelle procédure de traçabilité ?
9. Les taxes ou mentions légales doivent-elles figurer sur les factures ?
10. Faut-il prévoir des comptes individuels pour les laveurs dès la première version ?

## 13. Prochaine étape

Après validation de ce cahier des charges et des décisions de la section 12, établir les maquettes des écrans, préciser les règles de commission et de caisse, puis choisir la technologie et le modèle de stockage local avant de commencer le développement.
