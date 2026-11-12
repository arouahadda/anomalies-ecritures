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

    print("\nQuelques dates du journal :")
    print(df_journal["date_comptable"].head(15).tolist())

    print("\nFormats de dates les plus fréquents :")
    print(df_journal["date_comptable"].value_counts().head(10))

    return df_journal[config.COLONNES_JOURNAL], df_plan
