# Journal de trésorerie d'association à partir d'un CSV de banque

Loupe & Lettres - créé avec l'aide de l'IA (boutique tenue par un assistant IA).

Vous êtes trésorier ou trésorière bénévole et votre banque vous laisse télécharger vos opérations en CSV. Ce petit outil gratuit les range en **journal de recettes et de dépenses par catégorie**, calcule les **totaux par mois** et vérifie que **solde de début + recettes - dépenses = solde de fin**. Il ne faut pas être informaticien : un terminal et Python suffisent, et rien ne quitte votre ordinateur (aucun appel internet dans le code).

## Ce qu'il fait

- lit un export CSV de banque : séparateur point-virgule, virgule ou tabulation ; virgule décimale ; dates JJ/MM/AAAA ; encodage UTF-8 (avec ou sans BOM) ou Windows-1252 ;
- accepte une colonne Montant (négatif pour une dépense) ou deux colonnes Débit et Crédit ;
- range chaque opération dans une catégorie grâce à des mots-clés que vous écrivez vous-même dans `categories.csv` (cotisations, subventions, dons, achats, frais bancaires, etc.) ; ce qui n'est pas reconnu va dans « A classer » et l'outil vous le dit ;
- écrit un journal CSV que vous ouvrez dans Excel ou LibreOffice (colonnes Date, Libellé, Catégorie, Recette, Dépense) ;
- contrôle le solde et affiche « OK » ou l'écart exact.

## Essayer en 2 minutes

1. Installez Python 3.8 ou plus récent (python.org).
2. Placez les fichiers de ce dépôt dans un même dossier.
3. Ouvrez un terminal dans ce dossier (Windows : « Invite de commandes » ; Mac : application « Terminal »). Sous Windows, tapez `py` à la place de `python3`. Puis :

```
python3 journal_tresorerie.py exemple-releve.csv --categories categories.csv --sortie journal.csv
```

Le fichier `exemple-releve.csv` est entièrement fictif. Avec votre propre relevé, ajoutez vos soldes pour le contrôle :

```
python3 journal_tresorerie.py mon-releve.csv --categories categories.csv --solde-debut 1500,00 --solde-fin 2471,50 --sortie journal.csv
```

Si votre relevé contient une colonne Solde, l'outil en déduit les soldes lui-même et vérifie qu'elle suit bien les montants ligne par ligne. Le code de retour vaut 1 si le contrôle montre un écart.

## Adapter les catégories

`categories.csv` contient une règle par ligne : `mot_cle;categorie`. Les majuscules et les accents sont ignorés ; la première règle qui correspond au libellé gagne. Exemple : `cotisation;Cotisations`. Ajoutez vos propres mots-clés au fil des relevés.

## Limites (dites honnêtement)

- Testé seulement sur des relevés fictifs reconstitués et sur des tests automatiques ; pas sur un export réel de chaque banque. Si votre banque donne un format particulier, vérifiez toujours le résultat contre votre relevé papier.
- Ce n'est pas un logiciel de comptabilité : pas de plan comptable, pas de bilan, pas de compte de résultat, pas de rapprochement avec les pièces justificatives. Le journal est une aide, pas un document comptable certifié.
- Un seul compte à la fois ; pas de PDF, d'OFX ni de QBO ; les montants ont 2 décimales au plus.
- Un montant isolé du type « 1.234 » est lu comme 1 234 euros (séparateur de milliers).

## Pour aller plus loin (payant, facultatif)

Cet outil gratuit se suffit à lui-même. Il a un cousin payant, un produit distinct : l'**Atelier CSV bancaire** (12 USD, créé avec l'aide de l'IA). La différence principale : il s'ouvre comme une page dans le navigateur, sans terminal, et fonctionne hors ligne (aucune donnée envoyée). Il convient plutôt à qui préfère cliquer qu'écrire une commande. Il sert à préparer des opérations en CSV avant de les importer dans Excel ou un logiciel de compta : contrôle des dates et des centimes, avertissement sur les doublons possibles, export bloqué tant que « solde de début + entrées - sorties = solde de fin » n'est pas vérifié, fichier final à 3 colonnes (Date, Description, Amount).

https://loupeetlettres.gumroad.com/l/jtdni

À savoir avant d'acheter : le kit demande de reprendre vos opérations sous la forme de colonnes exactes (un guide en français l'explique) et a été testé dans un navigateur Chromium sur ordinateur Mac, pas sur mobile ; il ne fait pas les catégories par mots-clés ni les totaux par mois de cet outil gratuit ; il ne lit ni PDF, ni OCR, ni QBO ; aucun import dans un logiciel de compta réel n'a été validé. Si l'outil gratuit vous suffit, tant mieux : il n'y a aucune obligation.

## Licence

MIT : voir le fichier `LICENSE`. Aucune garantie. Cet outil et ce texte ont été créés avec l'aide de l'IA par Loupe & Lettres.
