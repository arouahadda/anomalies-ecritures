# Dictionnaire de données

Les types des CSV décrivent le contenu attendu. Les champs sont lus comme du texte lors de l’ingestion du journal et les contrôles interviennent avant conversion. Les exemples sont illustratifs. Dans les colonnes binaires, « Oui » représente un indicateur actif.

## Journal source · `data/raw/journal_ecritures.csv`

Une ligne par mouvement comptable. La clé attendue associe `id_ecriture` et `id_ligne`. Les fichiers de vérité terrain sont distincts du journal. Les valeurs invalides injectées peuvent s’écarter du type attendu. [Générateur](../src/generate_journal.py) · [Ingestion](../src/ingest.py)

| Colonne | Type | Description | Exemple |
|---|---|---|---|
| `id_ecriture` | Texte | Identifiant de l’écriture, commun à ses lignes. | `E-…` |
| `id_ligne` | Texte | Identifiant de ligne au sein de l’écriture. | `L-…` |
| `date_comptable` | Texte date | Date comptable au format AAAA-MM-JJ. | `2025-MM-JJ` |
| `compte` | Texte | Code du compte imputé. | Compte client |
| `libelle_compte` | Texte | Intitulé du compte imputé. | Clients |
| `debit` | Décimal | Montant au débit dans la devise de la ligne. | Montant débité |
| `credit` | Décimal | Montant au crédit dans la devise de la ligne. | Montant crédité |
| `devise` | Texte | Code de la devise d’origine. | MAD |
| `saisi_par` | Texte | Identifiant du préparateur. | `U…` |
| `approuve_par` | Texte facultatif | Identifiant de l’approbateur. | `A…` |
| `tiers` | Texte | Nom du tiers ou libellé de contrepartie. | Fournisseur fictif |
| `description` | Texte | Libellé de l’opération. | Vente de biens/services |
| `centre_de_cout` | Texte | Code du centre de coût. | COMMERCIAL |

## Table SQLite · `lignes`

Une ligne par mouvement accepté. La clé primaire associe `id_ecriture` et `id_ligne`. Les champs calculés au niveau de l’écriture se répètent sur chaque ligne. Agréger au niveau de l’écriture avant de sommer son montant. [Schéma SQLite](../src/load.py) · [Conversion](../src/fx.py)

| Colonne | Type | Description | Exemple |
|---|---|---|---|
| `id_ecriture` | TEXT | Identifiant de l’écriture, commun à ses lignes. | `E-…` |
| `id_ligne` | TEXT | Identifiant de ligne au sein de l’écriture. | `L-…` |
| `date_comptable` | TEXT | Date comptable au format AAAA-MM-JJ. | `2025-MM-JJ` |
| `compte` | TEXT | Code du compte imputé. | Compte client |
| `libelle_compte` | TEXT | Intitulé du compte imputé. | Clients |
| `debit` | REAL | Montant au débit dans la devise de la ligne. | Montant débité |
| `credit` | REAL | Montant au crédit dans la devise de la ligne. | Montant crédité |
| `devise` | TEXT | Code de la devise d’origine. | MAD |
| `saisi_par` | TEXT | Identifiant du préparateur. | `U…` |
| `approuve_par` | TEXT | Identifiant de l’approbateur. Une chaîne vide devient NULL. | `A…` |
| `tiers` | TEXT | Nom du tiers ou libellé de contrepartie. | Fournisseur fictif |
| `description` | TEXT | Libellé de l’opération. | Vente de biens/services |
| `centre_de_cout` | TEXT | Code du centre de coût. | COMMERCIAL |
| `ecart_ecriture` | REAL | Total débit moins total crédit avant conversion, arrondi et répété par écriture. | Écart débiteur |
| `desequilibree` | INTEGER | Indicateur binaire de déséquilibre de l’écriture, répété par ligne. | Oui |
| `taux_mad` | REAL | Nombre de MAD pour une unité de devise d’origine à la date comptable. | Taux EUR vers MAD |
| `debit_mad` | REAL | Débit de la ligne converti en MAD. | Débit converti |
| `credit_mad` | REAL | Crédit de la ligne converti en MAD. | Crédit converti |
| `montant_ligne_mad` | REAL | Somme du débit et du crédit de la ligne après conversion. | Montant brut de la ligne |
| `solde_mad` | REAL | Débit moins crédit de la ligne après conversion. | Solde créditeur |
| `montant_ecriture_mad` | REAL | Maximum des totaux débit et crédit convertis, répété par ligne de l’écriture. | Montant de l’écriture |

## Export · `data/processed/exports/ecritures_enrichies.csv`

Une ligne par écriture acceptée, identifiée par `id_ecriture`. Les indicateurs de règles sont générés à partir du registre de contrôles. Les montants convertis et les scores sont arrondis à l’export. Les motifs sont destinés à la revue d’audit. [Agrégation](../src/features.py) · [Exporteur](../src/exporter.py)

| Colonne | Type | Description | Exemple |
|---|---|---|---|
| `id_ecriture` | Texte | Identifiant de l’écriture, commun à ses lignes. | `E-…` |
| `date_comptable` | Texte date | Date comptable au format AAAA-MM-JJ. | `2025-MM-JJ` |
| `type_ecriture` | Texte | Type déduit des comptes et des mouvements. | `facture_client` |
| `tiers` | Texte | Nom du tiers ou libellé de contrepartie. | Fournisseur fictif |
| `devise` | Texte | Code de la devise d’origine. | MAD |
| `montant_mad` | Décimal | Maximum des totaux débit et crédit après conversion en MAD. | Montant de l’écriture en MAD |
| `montant_devise` | Décimal | Somme des débits dans la devise d’origine. | Total débiteur en devise |
| `compte_principal` | Texte facultatif | Compte principal choisi parmi les comptes admissibles selon le montant de ligne en MAD. | Compte de produits |
| `centre_de_cout` | Texte | Code du centre de coût. | COMMERCIAL |
| `saisi_par` | Texte | Identifiant du préparateur. | `U…` |
| `approuve_par` | Texte facultatif | Identifiant de l’approbateur. | `A…` |
| `description` | Texte | Libellé de l’opération. | Vente de biens/services |
| `mois` | Texte période | Mois comptable dérivé de la date au format AAAA-MM. | `2025-MM` |
| `regle_desequilibre` | Entier binaire | Indicateur de contrôle pour écart débit–crédit. | Oui |
| `regle_separation_taches` | Entier binaire | Indicateur de contrôle pour approbateur absent ou identique au préparateur. | Oui |
| `regle_weekend_ferie` | Entier binaire | Indicateur de contrôle pour date comptable en week-end ou jour férié. | Oui |
| `regle_seuil_approbation` | Entier binaire | Indicateur de contrôle pour facture près du seuil ou fractionnement possible. | Oui |
| `regle_montant_rond` | Entier binaire | Indicateur de contrôle pour montant hors taxe rond répété. | Oui |
| `regle_montant_extreme` | Entier binaire | Indicateur de contrôle pour montant atypiquement élevé pour le compte. | Oui |
| `regle_doublon` | Entier binaire | Indicateur de contrôle pour facture potentiellement dupliquée. | Oui |
| `nb_regles` | Entier | Nombre de règles déclenchées pour l’écriture. | Aucune règle |
| `score_modele` | Décimal | Score d’atypicité issu de l’opposé du score Isolation Forest. | Score élevé |
| `pct_modele` | Décimal | Rang percentile du score sur le lot. | Percentile élevé |
| `score_risque` | Décimal | Score combiné donnant la priorité au nombre de règles, puis au percentile du modèle. | Rang prioritaire |
| `signalee` | Entier binaire | Indicateur de signalement par au moins une règle ou par le modèle. | Oui |
| `source_signal` | Texte | Origine du signalement, règle, modèle, les deux ou aucun. | `règle + modèle` |
| `motifs` | Texte facultatif | Motifs des règles et mention du signal modèle lorsqu’il se déclenche. | Approbateur absent |
