import pandas as pd
import time
import logging

from . import config
from . import ingest
from . import validate
from . import fx
from . import load

logger = logging.getLogger(__name__)

def configurer_logging():
    config.creer_dossier()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.FileHandler(config.FICHIER_LOG, mode="w", encoding="utf-8"),
        ],
        force=True
    )

def executer_pipeline():
    """Executer l'ensemble du pipeline ETL"""
    t0 = time.perf_counter()
    logger.info("==== DEBUT DU PIPELINE ====")

    # 1. Lecture
    df_journal, df_plan = ingest.lire_sources()
    logger.info("Lignes lues : %d | comptes du plan: %d", len(df_journal), len(df_plan))

    # 2. Validation & signalement des desequilibres
    df_valides, df_rejets = validate.valider_lignes(df_journal, df_plan)
    df_valides = validate.signaler_desequilibres(df_valides)

    # 3. Recuperation des taux de changes & conversion en MAD
    df_taux = fx.obtenir_taux(f"{config.EXERCICE}-01-01", f"{config.EXERCICE}-12-31")
    df_valides = fx.convertir_mad(df_valides, df_taux)

    # 4. Chargement les donnees + fichier de rejets
    load.charger_donnees(df_valides, df_rejets, df_plan, df_taux)
    df_rejets.to_csv(config.FICHIER_REJETS, index=False, encoding="utf-8")

    # 5. Bilan
    duree = time.perf_counter() - t0
    n_ecr_rejetees = df_rejets["id_ecriture"].nunique()
    n_deseq = df_valides.loc[df_valides["desequilibree"] == 1, "id_ecriture"].nunique()
    par_motif = (
        df_rejets["motif_rejet"].str.split(";").explode().value_counts()
        if not df_rejets.empty else pd.Series(dtype=int)
    )
    logger.info("Lignes lues: %d | validees : %d | rejetees: %d"
                ,len(df_journal), len(df_valides), len(df_rejets))
    logger.info("Ecritures rejetees : %d ", n_ecr_rejetees)
    for motif, n in par_motif.items():
        logger.info("   rejets - %s : %d", motif, n)
    logger.info("Ecritures desequilibrees signalees : %d ", n_deseq)
    logger.info("Durée : %.1f s", duree)

    bilan = {
        "lignes_lues": len(df_journal),
        "lignes_acceptees": len(df_valides),
        "lignes_rejetees": len(df_rejets),
        "ecritures_rejetees": df_rejets["id_ecriture"].nunique(),
        "ecritures_desequilibrees_signalees": int(df_valides.loc[df_valides["desequilibree"] == 1, "id_ecriture"].nunique()),
        "duree_secondes": round(time.perf_counter() - t0, 1),
    }
    par_motif = df_rejets["motif_rejet"].str.split("; ").explode().value_counts()
    for motif, n in par_motif.items():
        bilan[f"rejets_{motif}"] = int(n)
    pd.DataFrame({"mesure": list(bilan),
                "valeur": pd.Series(list(bilan.values()), dtype=object)}).to_csv(
        config.DATA_PROCESSED / "bilan_ingestion.csv", index=False, encoding="utf-8")

    print("==== PIPELINE TERMINEEE ====")

if __name__ == "__main__":
    configurer_logging()
    executer_pipeline()