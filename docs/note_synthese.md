# Note de synthèse à l’équipe d’audit

## Objectif

Évaluer l’intérêt d’un test automatisé des écritures comptables pour sélectionner les opérations à examiner, à partir d’un grand livre synthétique de l’exercice **2025**. Une anomalie constitue un point d’investigation. La qualification d’une fraude nécessite des travaux complémentaires.

## Procédures

Nous avons rapproché les lignes lues, acceptées et mises en quarantaine, puis converti en MAD les montants des écritures valides. Les écritures déséquilibrées ont été conservées pour contrôle. Nous avons comparé sept règles explicables, un modèle Isolation Forest et leur combinaison aux anomalies injectées. Le test de Benford portait sur la distribution des premiers chiffres. Les doublons ont également été évalués par paires lorsque la copie et l’original étaient disponibles.

## Constats

Sur **51 413 lignes lues**, **50 896** ont été acceptées et **517** rejetées, représentant **206 écritures**. La population analysée compte **21 222 écritures** et **318 anomalies injectées**.

Sur la moitié évaluation, les règles ont signalé **251 écritures**, avec une précision de **0,490** et un rappel de **0,904**. La combinaison conserve ce rappel et abaisse la précision à **0,429**. À **q = 0,5 %**, elle ajoute **36 fausses alertes** et ne retrouve aucune anomalie supplémentaire. La précision moyenne du classement passe de **0,534** à **0,777**. La règle de seuil d’approbation concentre **123 fausses alertes**. Parmi **21** paires signalées, **19** correspondent aux paires connues. Deux paires étaient non évaluables en raison du rejet de l’original. Benford ne retrouve aucun des **5 fournisseurs** ciblés par l’injection de montants ronds.

## Limites

Les données synthétiques produisent des résultats optimistes. Le générateur reprend les définitions de plusieurs contrôles et le jeu normal ne contient aucun montant rond du type recherché. Le modèle s’ajuste sur le lot complet avant l’affectation des moitiés. Les résultats caractérisent ce lot. Les factures rapprochées peuvent relever d’une activité habituelle et la distribution resserrée limite l’applicabilité de Benford. Les montants signalés représentent des écritures à examiner.

## Suites

Comprendre le processus comptable et les politiques d’approbation avec l’équipe d’audit. Rapprocher les exceptions des factures et bons de commande, distinguer la proximité du seuil du fractionnement présumé, puis valider le classement sur une population indépendante à charge de revue constante.
