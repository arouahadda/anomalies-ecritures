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

FICHIER_TAUX_SECOURS = DATA_REF / "taux_change_secours.csv"

FICHIER_DB = DATA_PROCESSED / "journal.db"
FICHIER_REJETS = DATA_PROCESSED / "rejets.db"
FICHIER_BILAN = DATA_PROCESSED / "bilan_ingestion.csv"
TOLERANCE_EQUILIBRE = 0.005

COLONNES_JOURNAL = [
    "id_ecriture", "id_ligne", "date_comptable", "compte", "libelle_compte",
    "debit", "credit", "devise", "saisi_par", "approuve_par",
    "tiers", "description", "centre_de_cout",
]

COLONNES_OBLIGATOIRES = [c for c in COLONNES_JOURNAL if c != "approuve_par"]

def creer_dossier():
    for dossier in (DATA_RAW, DATA_REF, DATA_PROCESSED, DOSSIER_LOGS):
        dossier.mkdir(parents=True, exist_ok=True)

DOSSIER_LOGS = ROOT / "logs"
FICHIER_LOG = DOSSIER_LOGS / "pipeline.log"
DOSSIER_SQL = ROOT / "sql"

SEED = 42
EXERCICE = 2025
SEUIL_APPROBATION = 10_000

TVA = 0.20
TAUX_GENERATION = {"MAD": 1.0, "EUR": 10.8, "USD": 9.9} # Ces taux servent seulement à fabriquer des montants réalistes en devise étrangère. Le pipeline utilisera plus tard les vrais taux de l’API.

JOURS_FERIES = holidays.country_holidays('MA', years=[EXERCICE])

N_ACHATS = 6000
N_VENTES = 5800
N_CAISSE = 400

DEVISES_CONNUES = ["MAD", "EUR", "USD"]

TAUX_ANOMALIES = 0.015
REPARTITION_ANOMALIES = {
    "desequilibre": 0.14, "separation_taches": 0.15, "doublon": 0.14,
    "montant_rond": 0.14, "weekend_ferie": 0.17,
    "seuil_approbation": 0.15, "montant_extreme": 0.11,
}
TAUX_ERREURS_QUALITE = 0.004

SEUIL_ZONE_BASSE = 0.90 # zone "juste sous seuil"
FENETRE_FRACTIONNEMENT_JOURS = 2 # facture d'un meme fournisseur a moin de n jour
FENETRE_DOUBLONS_JOURS = 7
FRAGMENT_MIN = 0.5 # facture fractionnee a moi de 35% du seuil
RONDS_MIN_PAR_FOURNISSEUR = 3 # nombre minimal de factures rondes chez un meme fournisseur
Z_EXTREME = 4.0  # seuil du z-score robuste (mediane/MAD) sur le log du montant

N_ARBRES = 300
Q_MODELE = 0.005

def creer_dossiers():
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    DOSSIER_LOGS.mkdir(parents=True, exist_ok=True)