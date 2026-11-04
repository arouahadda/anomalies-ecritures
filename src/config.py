from datetime import date
from pathlib import Path
import holidays

ROOT = Path(__file__).resolve().parents[1]

DATA_RAW = ROOT / "data" / "raw"
DATA_REF = ROOT / "data" / "reference" 
DATA_PROCESSED = ROOT / "data" / "processed"

FICHIER_JOURNAL = DATA_RAW / "journal_ecritures.csv"
FICHIER_VERITE = DATA_RAW / "verite_terrain.csv" 
FICHIER_VERITE_QUALITE = DATA_RAW / "verite_terrain_qualite.csv"
FICHIER_PLAN = DATA_REF / "plan_comptable.csv"
FICHIER_QUALITE = DATA_RAW / "verite_terrain_qualite.csv"

SEED = 42
EXERCICE = 2025
SEUIL_APPROBATION = 10_000

TVA = 0.20
TAUX_GENERATION = {"MAD": 1.0, "EUR": 10.8, "USD": 9.9} # Ces taux servent seulement à fabriquer des montants réalistes en devise étrangère. Le pipeline utilisera plus tard les vrais taux de l’API.

JOURS_FERIES = holidays.country_holidays('MA', years=[EXERCICE])

N_ACHATS = 6000
N_VENTES = 5800
N_CAISSE = 400

TAUX_ANOMALIES = 0.015
REPARTITION_ANOMALIES = {
    "desequilibre": 0.14, "separation_taches": 0.15, "doublon": 0.14,
    "montant_rond": 0.14, "weekend_ferie": 0.17,
    "seuil_approbation": 0.15, "montant_extreme": 0.11,
}
TAUX_ERREURS_QUALITE = 0.004
