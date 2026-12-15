import logging
import shutil

import numpy as np
import pandas as pd

from . import benford, comparer, config, evaluate, model

logger = logging.getLogger(__name__)

DOSSIER_EXPORTS = config.DATA_PROCESSED / "exports"
NOMS_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin",
            "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
NOMS_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

def table_ecritures(resultat, q):
    """Une ligne par ecriture: montants, drapeaux des regles, score du modele, score du risque, motifs"""
    regles = [c for c in resultat.columns if c.startswith("regle_")]
    t = resultat[["id_ecriture", "date_comptable", "type_ecriture", "tiers", "devise", "montant_mad",
                  "montant_devise", "compte_principal", "centre_de_cout", "saisi_par", "approuve_par",
                  "description"]].copy()
    t["mois"] = t["date_comptable"].str[:7]
    t["montant_mad"] = t["montant_mad"].round(2)
    t["montant_devise"] = t["montant_devise"].round(2)
    for c in regles:
        t[c] = resultat[c].astype(int)
    t["nb_regles"] = resultat["nb_regles"].astype(int)
    for c in ("score_modele", "pct_modele", "score_risque"):
        t[c] = resultat[c].round(4)

    par_regle = resultat["nb_regles"] > 0
    par_modele = model.signal_modele(resultat, q)
    t["signalee"] = (par_regle | par_modele).astype(int)
    t["source_signal"] = np.select([par_regle & par_modele, par_regle, par_modele],
                                   ["règle + modèle", "règle", "modèle"], "aucun")
    motif_modele = f"Parmis les {q:.1%} d'ecritures les plus atypiques pour le modele"
    separateur = np.where(resultat["raisons"] == "", "", " | ")
    t["motifs"] = np.where(par_modele, resultat["raisons"] + separateur + motif_modele, resultat["raisons"])
    return t

def resume_signalements(resultat, q):
    """Nombre d'ecritures et montant signales par chaque regles , par le modele et par la combinason"""
    lignes = []
    for c in [c for c in resultat.columns if c.startswith("regle_")]:
        m = resultat[c]
        lignes.append({"signal": c[len("regle_"):], "n_ecritures": int(m.sum()),
                       "montant_mad": round(float(resultat.loc[m, "montant_mad"].sum()), 2)})
    for nom, m in (("modele", model.signal_modele(resultat, q)), ("combinaison", model.signal_combine(resultat, q))):
        lignes.append({"signal": nom, "n_ecritures": int(m.sum()),
                       "montant_mad": round(float(resultat.loc[m, "montant_mad"].sum()), 2)})
    return pd.DataFrame(lignes)

def tables_evaluation(resultat, verite, q):
    """Evaluation (compare aux anomalies injectees) pour les deux moities"""
    regles, methodes, par_type = [], [], []
    for moitie in ("calibration", "evaluation"):
        regles.append(evaluate.evaluer_regles(resultat, verite, moitie).assign(moitie=moitie))
        methodes.append(evaluate.evaluer_methodes(resultat, verite, q, moitie).assign(moitie=moitie))
        par_type.append(evaluate.rappel_par_type_methodes(resultat, verite, q, moitie).assign(moitie=moitie))
    return pd.concat(regles), pd.concat(methodes), pd.concat(par_type)

def table_signalements(resultat, q):
    """Une ligne par (écriture, signal) : permet de compter et filtrer les anomalies PAR TYPE dans Power BI
    (une écriture signalée par deux règles apparaît deux fois, une par règle)."""
    lignes = []
    for c in [c for c in resultat.columns if c.startswith("regle_")]:
        nom = c[len("regle_"):]
        m = resultat[c]
        lignes.append(pd.DataFrame({"id_ecriture": resultat.loc[m, "id_ecriture"], "signal": nom,
                                    "raison": resultat.loc[m, f"raison_{nom}"]}))
    m = model.signal_modele(resultat, q)
    lignes.append(pd.DataFrame({"id_ecriture": resultat.loc[m, "id_ecriture"], "signal": "modele",
                                "raison": f"Parmi les {q:.1%} d'écritures les plus atypiques pour le modèle"}))
    return pd.concat(lignes, ignore_index=True)

def dim_comptes():
    return pd.read_csv(config.FICHIER_PLAN, dtype=str)

def dim_utilisateurs(resultat):
    """Role deduit de la convention d'identifiants : U.. saisissent, A.. approuvent"""
    ids = sorted(set(resultat["saisi_par"].dropna()) | set(resultat["approuve_par"].dropna()))
    return pd.DataFrame({"id_utilisateur": ids,
                         "role": ["Approbateur" if i.startswith("A") else "Saisie" for i in ids]})

def dim_calendrier():
    dates = pd.date_range(f"{config.EXERCICE}-01-01", f"{config.EXERCICE}-12-31")
    feries = set(config.JOURS_FERIES)
    return pd.DataFrame({
        "date_comptable": dates.strftime("%Y-%m-%d"),
        "annee": dates.year, "mois": dates.strftime("%Y-%m"), "numero_mois": dates.month,
        "nom_mois": [NOMS_MOIS[m - 1] for m in dates.month],
        "jour_semaine": dates.dayofweek, "nom_jour": [NOMS_JOURS[d] for d in dates.day_of_week],
        "est_weekend": (dates.dayofweek >= 5).astype(int),
        "est_ferie": [int(d.date() in feries) for d in dates],
    })


def _ecrire(df, nom):
    DOSSIER_EXPORTS.mkdir(parents=True, exist_ok=True)
    df.to_csv(DOSSIER_EXPORTS / nom, index=False, encoding="utf-8-sig")   # BOM : s'ouvre bien dans Excel et Power BI
    logger.info("Export : %-32s %7d lignes", nom, len(df))


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    q = config.Q_MODELE
    resultat = comparer.preparer_resultat()
    verite = evaluate.charger_verite()

    # 1. Ce que verrait l'auditeur (sans vérité terrain)
    _ecrire(table_ecritures(resultat, q), "ecritures_enrichies.csv")
    _ecrire(resume_signalements(resultat, q), "resume_signalements.csv")
    _ecrire(table_signalements(resultat, q), "signalements.csv")

    # 2. Benford
    _ecrire(benford.distribution_globale(resultat), "benford_distribution.csv")
    _ecrire(benford.tableau_par_groupe(resultat, "compte_principal"), "benford_par_compte.csv")
    _ecrire(benford.tableau_par_groupe(resultat, "tiers"), "benford_par_fournisseur.csv")

    # 3. Évaluation contre la vérité terrain (page « méthode » du tableau de bord)
    regles, methodes, par_type = tables_evaluation(resultat, verite, q)
    _ecrire(regles, "evaluation_regles.csv")
    _ecrire(methodes, "evaluation_methodes.csv")
    _ecrire(par_type, "evaluation_rappel_par_type.csv")

    # 4. Bilan d'ingestion (produit par le pipeline)
    bilan = getattr(config, "FICHIER_BILAN", config.DATA_PROCESSED / "bilan_ingestion.csv")
    if bilan.exists():
        DOSSIER_EXPORTS.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(bilan, DOSSIER_EXPORTS / "bilan_ingestion.csv")
        logger.info("Export : %-32s copié", "bilan_ingestion.csv")
    else:
        logger.warning("Bilan d'ingestion introuvable (%s) : lancez d'abord le pipeline", bilan)

    # 5. Tables de dimension pour les relations Power BI
    _ecrire(dim_comptes(), "dim_comptes.csv")
    _ecrire(dim_utilisateurs(resultat), "dim_utilisateurs.csv")
    _ecrire(dim_calendrier(), "dim_calendrier.csv")


if __name__ == "__main__":
    main()