import pandas as pd
from . import config

def lire_sources():
    """Charges le journal comptable et le plan comptable sans conversion automatique"""
    for fichier in (config.FICHIER_JOURNAL, config.FICHIER_PLAN):
        if not fichier.exists():
            raise FileNotFoundError(f"Fichier introuvable : {fichier}")

    df_journal = pd.read_csv(
        config.FICHIER_JOURNAL,
        dtype = str,
        keep_default_na = False
    )

    df_plan = pd.read_csv(
        config.FICHIER_PLAN,
        dtype = str,
        keep_default_na = False
    )

    return df_journal[config.COLONNES_JOURNAL], df_plan
