import logging
import sqlite3
from . import config
import pandas as pd

logger = logging.getLogger(__name__)

COLONNES_LIGNES = config.COLONNES_JOURNAL + [
    "ecart_ecriture", "desequilibree", "taux_mad", "debit_mad", "credit_mad",
    "montant_ligne_mad", "solde_mad", "montant_ecriture_mad"
]
COLONNES_REJETS = config.COLONNES_JOURNAL + ["motif_rejet"]

def initialiser_db():
    """ Creer une nouvelle base de donnees SQLite"""
    config.creer_dossiers()

    if config.FICHIER_DB.exists():
        config.FICHIER_DB.unlink()

    connexion = sqlite3.connect(config.FICHIER_DB)
    return connexion

def creer_tables(connexion):
    """Creer les 4 tables de la base de donnees"""
    curseur = connexion.cursor()

    curseur.execute("""
        CREATE TABLE lignes(
            id_ecriture TEXT,
            id_ligne TEXT,
            date_comptable TEXT,
            compte TEXT,
            libelle_compte TEXT,
            debit REAL,
            credit REAL,
            devise TEXT,
            saisi_par TEXT,
            approuve_par TEXT,
            tiers TEXT,
            description TEXT,
            centre_de_cout TEXT,
            ecart_ecriture REAL,
            desequilibree INTEGER,
            taux_mad REAL,
            debit_mad REAL,
            credit_mad REAL,
            montant_ligne_mad REAL,
            solde_mad REAL,
            montant_ecriture_mad REAL,
            PRIMARY KEY (id_ecriture, id_ligne)
        )
    """)

    curseur.execute("""
        CREATE TABLE rejets(
            id_ecriture TEXT,
            id_ligne TEXT,
            date_comptable TEXT,
            compte TEXT,
            libelle_compte TEXT,
            debit TEXT,
            credit TEXT,
            devise TEXT,
            saisi_par TEXT,
            approuve_par TEXT,
            tiers TEXT,
            description TEXT,
            centre_de_cout TEXT,
            motif_rejet TEXT
        )     
    """)

    curseur.execute("""
        CREATE TABLE plan_comptable (
            compte TEXT PRIMARY KEY,
            libelle_compte TEXT,
            classe TEXT
        )
    """)

    curseur.execute("""
        CREATE TABLE taux_change (
            date TEXT,
            devise TEXT,
            taux_mad REAL,
            PRIMARY KEY (date, devise)
        )
    """)

    curseur.execute("CREATE INDEX idx_lignes_date ON lignes (date_comptable)")
    curseur.execute("CREATE INDEX idx_lignes_tiers ON lignes (tiers)")

def charger_tables(connexion, df_valides, df_rejets, df_plan, df_taux):
    """Inserer les Dataframes dans les tables SQLite"""

    df_valides = df_valides[COLONNES_LIGNES].copy()
    df_valides ["approuve_par"] = df_valides["approuve_par"].where(df_valides["approuve_par"] != "", None)

    df_rejets = df_rejets[COLONNES_REJETS].copy()

    df_taux = df_taux[["date", "devise", "taux_mad"]].copy()
    df_taux["date"] = pd.to_datetime(df_taux["date"]).dt.strftime("%Y-%m-%d")

    df_valides.to_sql("lignes", connexion, if_exists="append", index=False)
    df_rejets.to_sql("rejets", connexion, if_exists="append", index=False)
    df_plan[["compte", "libelle_compte", "classe"]].to_sql(
        "plan_comptable", connexion, if_exists="append", index=False)
    df_taux.to_sql("taux_change", connexion, if_exists="append", index=False)

def charger_donnees(df_valides, df_rejets, df_plan, df_taux):
    """Initialiser la base et charger toutes les donnees"""
    connexion = initialiser_db()

    try:
        with connexion:
            creer_tables(connexion)
            charger_tables(connexion, df_valides, df_rejets, df_plan, df_taux)

        logger.info("Base creee: %s", config.FICHIER_DB)
    finally:
        connexion.close()
