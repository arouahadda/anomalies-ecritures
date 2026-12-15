# Détection d’anomalies dans les écritures comptables

Ce projet de portfolio applique des contrôles de qualité et des tests d’écritures à un grand livre synthétique.
Le pipeline rapproche les populations traitées, produit des signalements motivés et exporte les résultats pour Qlik Sense.

> **English summary**
>
> This portfolio project screens synthetic general ledger entries using explainable audit rules, Benford analysis and Isolation Forest.
> It reconciles accepted and rejected records and exports the results for review in Qlik Sense.
> The benchmark shows that, at the configured threshold, the model improves ranking while adding review workload without recovering additional injected anomalies.

[Dictionnaire de données](docs/dictionnaire_donnees.md) · [Note de synthèse pour l’équipe d’audit](docs/note_synthese.md)

## Objectif et démarche

Le projet illustre le test des écritures comptables (*journal entry testing*). Ce type de procédure s’inscrit dans le contexte d’ISA 240 et des travaux de l’auditeur sur le risque de contournement des contrôles par la direction. Le prototype aide à sélectionner les écritures à examiner. Une anomalie est un point à investiguer et ne constitue pas une preuve de fraude. [Référence ISA 240, IAASB](https://www.iaasb.org/consultations-projects/auditor-s-responsibility-consider-fraud-audit-financial-statements-isa-240)

## Données

Le journal est entièrement synthétique et couvre l’exercice **2025**. La génération du journal utilise une graine fixée. Reproduire les résultats suppose également de conserver les mêmes dépendances et les mêmes taux de change.

Le journal comprend notamment des factures et règlements fournisseurs, des ventes et encaissements clients, des écritures de caisse, des loyers, des frais bancaires et des écritures de paie. Les devises simulées sont le MAD, l’EUR et l’USD.

| Anomalie injectée | Effectif |
|---|---:|
| Week-end ou jour férié | 54 |
| Séparation des tâches | 48 |
| Seuil d’approbation | 48 |
| Déséquilibre | 45 |
| Doublon | 45 |
| Montant rond | 45 |
| Montant extrême | 33 |
| **Total** | **318** |

Les anomalies représentent environ **1,5 %** des écritures. Le générateur produit des fichiers séparés pour les labels d’anomalies et les erreurs de qualité. Les résultats sont plus optimistes que ceux attendus sur des données réelles.

## Architecture

```text
Generateur -> Ingestion -> Validation -> Conversion MAD (API / secours)
                                |                        |
                                v                        v
                              Rejets                   SQLite
                                                         |
                                                         v
                               Regles / Benford / Isolation Forest
                                      |                  |
                                      v                  |
Labels synthetiques ------------> Evaluation            |
                                      |                  |
                                      +------> Exports <-+
                                                 |
                                                 v
                                       Tableau de bord Qlik
```

| Module | Rôle |
|---|---|
| [`config.py`](src/config.py) | Centralise les chemins, le calendrier, la graine et les paramètres. |
| [`reference_data.py`](src/reference_data.py) | Définit le plan comptable simplifié. |
| [`generate_journal.py`](src/generate_journal.py) | Génère le journal et les labels de référence. |
| [`ingest.py`](src/ingest.py) | Lit le journal et le plan comptable en CSV. |
| [`validate.py`](src/validate.py) | Valide les lignes, met les écritures en quarantaine et signale les écarts. |
| [`fx.py`](src/fx.py) | Prépare les taux de change et convertit les montants en MAD. |
| [`load.py`](src/load.py) | Crée et charge les tables SQLite. |
| [`pipeline.py`](src/pipeline.py) | Orchestre l’ingestion et produit le bilan. |
| [`controle_ingestion.py`](src/controle_ingestion.py) | Compare les rejets et déséquilibres aux injections. |
| [`explorer_sql.py`](src/explorer_sql.py) | Exécute les requêtes exploratoires. |
| [`features.py`](src/features.py) | Agrège les lignes au niveau de l’écriture et dérive ses caractéristiques. |
| [`rules.py`](src/rules.py) | Calcule les indicateurs et les motifs par règle. |
| [`benford.py`](src/benford.py) | Compare les distributions de premiers chiffres. |
| [`model.py`](src/model.py) | Calcule les variables, scores et percentiles d’Isolation Forest. |
| [`evaluate.py`](src/evaluate.py) | Calcule les métriques par règle, méthode et paire. |
| [`detect.py`](src/detect.py) | Affiche les résultats des règles et du diagnostic Benford. |
| [`calibrer.py`](src/calibrer.py) | Compare des paramètres de règles sur la moitié calibration. |
| [`comparer.py`](src/comparer.py) | Compare règles, modèle et combinaison, et analyse les erreurs. |
| [`exporter.py`](src/exporter.py) | Produit les tables CSV pour l’analyse et le tableau de bord. |

## Pipeline d’ingestion

Les sources sont le journal CSV, le plan comptable CSV et l’API de taux Frankfurter, avec un fichier CSV de secours. Les identifiants sont lus comme du texte. Les contrôles portent sur les champs requis, les dates, les devises, le plan de comptes, les montants et l’unicité de la clé de ligne.

Une ligne invalide entraîne la mise en quarantaine de son écriture entière afin de conserver des écritures complètes. Une écriture structurellement valide mais déséquilibrée reste dans la population contrôlée afin que l’auditeur puisse examiner l’écart.

Les résultats sont enregistrés dans `journal.db`, dans les tables `lignes`, `rejets`, `plan_comptable` et `taux_change`. Le bilan rapproche **51 413 lignes lues**, **50 896 acceptées** et **517 rejetées**, correspondant à **206 écritures** mises en quarantaine. Les motifs injectés sont **85 dates mal formatées**, **71 champs vides** et **50 devises inconnues**. Les **311 autres lignes** sont rejetées du fait de leur appartenance à une écriture en quarantaine. Le temps d’exécution du scénario de référence est indicatif, environ **3,5 secondes**, et varie selon le run et l’accès aux taux.

| Requête | Analyse |
|---|---|
| [Cumul mensuel](sql/01_cumul_mensuel_charges.sql) | Charges mensuelles et cumul par compte. |
| [Classement fournisseurs](sql/02_classement_fournisseurs.sql) | Concentration du montant des factures fournisseurs. |
| [Activité utilisateurs](sql/03_activite_utilisateurs.sql) | Volume journalier et variation de l’activité de saisie. |
| [Doublons candidats](sql/04_doublons_candidats.sql) | Factures aux mêmes fournisseur, devise et montant. |

## Détection

| Règle | Logique et paramètres du scénario |
|---|---|
| Déséquilibre | Signale un écart entre les totaux débit et crédit de l’écriture. |
| Séparation des tâches | Signale un approbateur absent ou identique au préparateur. |
| Week-end ou férié | Compare la date comptable aux week-ends et au calendrier marocain utilisé. |
| Seuil d’approbation | Signale des factures fournisseurs dans la zone à partir de **90 %** du seuil de **10 000 MAD**, ou des factures sous le seuil d’un même fournisseur qui le dépassent ensemble en **2 jours**, avec un fragment minimal de **50 %** du seuil. |
| Montants ronds | Signale les montants hors taxe ronds répétés pour un même fournisseur, à partir de **3** factures admissibles. |
| Valeurs extrêmes | Compare le logarithme du montant aux autres factures du compte principal par z-score robuste. Seuil **4,0**. |
| Doublons | Compare les factures adjacentes de même fournisseur, devise et montant d’origine dans une fenêtre de **7 jours**. |

**Benford.** Le test compare les premiers chiffres observés à la distribution attendue. Il calcule le chi carré et l’écart absolu moyen (MAD), interprété selon les seuils de Nigrini pour qualifier la conformité. La borne de non-conformité est **0,015**. La taille et l’étendue des montants conditionnent l’applicabilité au groupe.

**Isolation Forest.** Le modèle non supervisé utilise le logarithme du montant, le montant relatif robuste, le jour de la semaine, la fréquence du tiers et le volume d’écritures du préparateur à la date comptable. Il s’ajuste sans étiquettes.

**Combinaison.** Le nombre de règles déclenchées détermine d’abord le rang. Le percentile du modèle départage les écritures de même nombre de règles. Le signal binaire correspond à au moins une règle déclenchée ou à un percentile modèle dans la part supérieure fixée par **q = 0,5 %**.

## Méthode d’évaluation

Les labels injectés restent dans un fichier séparé. Les règles et le modèle calculent leurs mesures sans ces labels. Le module d’évaluation les charge pour le benchmark. Le générateur et le contrôle d’ingestion lisent aussi les labels pour leurs rapprochements.

Une séparation reproductible **50/50** répartit les écritures entre calibration et évaluation. Les scripts comparent les seuils sur la première moitié et présentent les mesures finales sur la seconde. Les seuils utilisés sont fixés dans la configuration. L’ajustement non supervisé, les percentiles et certaines statistiques de groupe utilisent toutefois le lot entier avant cette séparation. Les résultats décrivent donc une évaluation rétrospective du lot.

Les métriques par règle mesurent la correspondance avec son type d’anomalie. La comparaison des méthodes mesure la détection de tout type injecté. Les doublons sont aussi évalués par paires **(copie, original)** lorsque les deux écritures sont disponibles.

## Résultats

### Contrôles sur la moitié évaluation

| Règle | Précision | Rappel | Note |
|---|---:|---:|---|
| Déséquilibre | 1,00 | 1,00 | Correspondance avec le scénario injecté. |
| Séparation des tâches | 1,00 | 1,00 | Correspondance avec le scénario injecté. |
| Week-end ou férié | 1,00 | 1,00 | Calendrier commun au générateur et au contrôle. |
| Montants ronds | 1,00 | 1,00 | Le jeu normal ne contient pas ce motif. |
| Valeurs extrêmes | 0,32 | 0,77 | 0 fausse alerte sur une écriture normale. Les 21 autres signaux ont un autre label. |
| Seuil d’approbation | 0,07 | 0,53 | 123 fausses alertes sur des écritures normales. |
| Doublons par écriture | 0,78 | 0,82 | La vérité terrain désigne la copie. |
| Doublons par paire | 0,905 | 1,00 | 21 paires détectées dont 19 vraies. 2 paires non évaluables, l’original ayant été rejeté. |

### Comparaison des méthodes sur la moitié évaluation

| Méthode | Écritures signalées | Précision | Rappel | F1 | PR-AUC |
|---|---:|---:|---:|---:|---:|
| Règles seules | 251 | 0,490 | 0,904 | 0,636 | 0,534 |
| Isolation Forest seul | 46 | 0,217 | 0,074 | — | 0,087 |
| Combinaison | 287 | 0,429 | 0,904 | 0,582 | 0,777 |

La colonne `pr_auc` du code correspond à la précision moyenne (*average precision*). Le tiret indique une valeur absente du tableau de référence. Au seuil retenu, le modèle ajoute **0 anomalie** aux règles et **36 fausses alertes**. Son apport observé concerne le classement et le repérage partiel de valeurs extrêmes. Avec **q = 2 %**, la comparaison antérieure ajoutait **3 anomalies** et **171 fausses alertes**.

### Diagnostic Benford

| Population | Résultat |
|---|---|
| Global | MAD **0,0214**, au-dessus de **0,015**. |
| Par compte | **4** comptes non conformes, MAD de **0,0179** à **0,0707**. |
| Par fournisseur | **30** groupes non applicables car trop resserrés et **15** non conformes. |
| Fournisseurs avec montants ronds injectés | Aucun des **5** dans les premiers rangs du test, avec des rangs de **9, 18, 19, 35 et 36** sur **45**. |

## Limites

- Les données synthétiques ne reproduisent pas le bruit réel. Avant une application à un grand livre réel, il faut comprendre le processus comptable avec l’auditeur.
- Le générateur applique les mêmes définitions que les règles de déséquilibre, de séparation des tâches et de week-end ou férié. Leur résultat de **100 %** tient à cette symétrie et ne prouve pas leur performance sur des données réelles. Les jours fériés religieux sont approximatifs.
- Les données normales ne contiennent aucun montant rond du type recherché. Le résultat de **100 %** pour cette règle est donc trop facile à obtenir.
- Le seuil d’approbation est la règle la plus faible. Les fournisseurs actifs émettent naturellement des factures rapprochées dont la somme peut dépasser le seuil. Le réglage repose sur **31** anomalies en calibration et **17** en évaluation. Le rappel passe de **0,87** à **0,53**.
- La règle de valeurs extrêmes manque **3** anomalies dont les z-scores restent en dessous de **4,0** (**3,995**, **3,51** et **3,46**).
- Isolation Forest apporte peu en détection binaire dans ce lot. Le modèle n’utilise pas les résultats des règles comme variables. Son ajustement sur le lot complet empêche de traiter cette évaluation comme une validation indépendante.
- Benford s’applique mal aux montants resserrés. Il ne retrouve pas les fournisseurs ciblés et les montants ronds peuvent même rapprocher leur distribution de la loi attendue.
- Le label de doublon désigne uniquement la copie. L’évaluation par paire couvre la relation entre l’original et la copie et exclut les paires incomplètes.
- L’accès à l’application de démonstration dépend de l’essai Qlik Cloud, limité dans le temps. Le script permet de reprendre le chargement et les captures doivent documenter la restitution après l’essai.
- Une anomalie justifie un examen. Une conclusion sur une fraude exige des travaux d’audit et des éléments probants.

## Tableau de bord Qlik Sense

Les indicateurs de la vue d’ensemble portent sur le lot complet. Les **627 écritures signalées** sont des écritures distinctes. Les **705 signalements** comptent chacun des signaux associés à une écriture. Les **7,25 M MAD** représentent le montant des écritures signalées.

| Feuille | Contenu | Capture attendue |
|---|---|---|
| Vue d’ensemble | **21 222** écritures, **627** signalées, **705** signalements, taux **2,95 %**, montant **7,25 M MAD**. | [Vue d’ensemble](docs/dashboard_01_vue_ensemble.png) |
| Détail | Écritures à examiner, motifs et score de risque. | [Détail des écritures](docs/dashboard_02_detail.png) |
| Benford et qualité | Premiers chiffres, résultats par compte et bilan d’ingestion. | [Benford et qualité](docs/dashboard_03_benford_qualite.png) |

Le [script de chargement Qlik](qlik/charger_donnees.qvs) utilise les CSV de `data/processed/exports/`. Téléverser les CSV référencés dans l’espace de fichiers Qlik, adapter les chemins `lib://DataFiles/…` à la connexion affichée et charger les données dans l’éditeur de script.

**[CAPTURES QLIK À AJOUTER]** Les captures constituent la trace de la restitution après la fin de l’essai. Elles sont à déposer aux chemins indiqués ci-dessus.

## Installation et lancement

Depuis la racine du dépôt, activer un environnement virtuel Python. Le manifeste actuel liste aussi `pathlib` et `sqlite3`, fournis avec Python, et peut bloquer l’installation telle quelle. Si la première commande échoue pour cette raison, utiliser le manifeste après retrait de ces entrées redondantes. Le pipeline tente l’API Frankfurter et utilise le CSV de secours pour les erreurs réseau gérées.

```bash
pip install -r requirements.txt
python -m src.generate_journal
python -m src.pipeline
python -m src.controle_ingestion
python -m src.detect
python -m src.calibrer
python -m src.comparer
python -m src.exporter
python -m src.explorer_sql
python -m pytest -q
```

| Commande | Résultat attendu |
|---|---|
| `pip install -r requirements.txt` | Installe les dépendances, sous réserve du point indiqué ci-dessus. |
| `python -m src.generate_journal` | Écrit le journal, les labels et le plan comptable. |
| `python -m src.pipeline` | Reconstruit SQLite, enregistre les rejets et écrit le bilan d’ingestion. |
| `python -m src.controle_ingestion` | Affiche les rapprochements entre injections, rejets et déséquilibres. |
| `python -m src.detect` | Affiche les résultats des règles, des doublons et de Benford. |
| `python -m src.calibrer` | Affiche les grilles de paramètres sur la calibration. |
| `python -m src.comparer` | Affiche les métriques et les erreurs par méthode. |
| `python -m src.exporter` | Produit les tables CSV, notamment les écritures et les signalements. |
| `python -m src.explorer_sql` | Affiche les résultats des requêtes d’exploration. |
| `python -m pytest -q` | Lance les tests après génération de la base requise par le contrôle de chargement. |

**Vérification du dépôt** · **35 tests réussis** dans l’environnement virtuel. Les tests couvrent notamment le rejet d’une écriture entière, la conservation d’un déséquilibre, les motifs de signalement, les paires en devise, les conditions d’application de Benford, le scoring et les exports.

## Pistes d’amélioration

- Tester le fractionnement à partir de références stables de commandes ou de factures et distinguer les deux signaux d’approbation.
- Mesurer la performance sur un lot indépendant et comparer les classements à charge de revue constante.
- Évaluer Polars pour les traitements de volumes plus importants. L’implémentation actuelle utilise pandas.
- Étudier une API FastAPI et un environnement Docker. Ces pistes restent à réaliser.
- Évaluer un LLM local pour reformuler les motifs à partir des seuls éléments probants disponibles. Cette fonctionnalité reste à réaliser.
