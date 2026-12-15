import logging

import pandas as pd

from . import config, evaluate, features, model, rules

logger = logging.getLogger(__name__)


def preparer_resultat():
    """Écritures + règles + modèle + séparation calibration / évaluation."""
    ecritures = features.charger_ecritures()
    resultat = rules.appliquer_regles(ecritures)
    resultat = model.ajouter_modele(resultat)
    resultat["moitie"] = evaluate.affecter_moitie(resultat)
    return resultat


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    pd.set_option("display.max_colwidth", 70)

    resultat = preparer_resultat()
    verite = evaluate.charger_verite()

    print("\n=== Calibration de q (part des écritures signalées par le modèle), moitié calibration ===")
    lignes = []
    for q in [0.005, 0.01, 0.015, 0.02, 0.03, 0.05]:
        t = evaluate.evaluer_methodes(resultat, verite, q, "calibration").set_index("methode")
        lignes.append({"q": q, "modele_signalees": t.loc["modele", "n_signalees"],
                       "modele_precision": t.loc["modele", "precision"], "modele_rappel": t.loc["modele", "rappel"],
                       "combine_signalees": t.loc["combine", "n_signalees"],
                       "combine_precision": t.loc["combine", "precision"],
                       "combine_rappel": t.loc["combine", "rappel"], "combine_f1": t.loc["combine", "f1"]})
    print(pd.DataFrame(lignes).to_string(index=False))

    q = config.Q_MODELE
    print(f"\n=== Évaluation finale, moitié évaluation, q = {q} ===")
    print(evaluate.evaluer_methodes(resultat, verite, q, "evaluation").to_string(index=False))
    print("\nApport du modèle par rapport aux règles :", evaluate.apport_modele(resultat, verite, q, "evaluation"))
    print("\nRappel par type d'anomalie et par méthode :")
    print(evaluate.rappel_par_type_methodes(resultat, verite, q, "evaluation").to_string(index=False))

    erreurs = evaluate.analyse_erreurs(resultat, verite, q, "evaluation")
    print("\n=== Faux positifs de la combinaison, par source du signal ===")
    print(erreurs["fp_par_source"].to_string())
    print("\nFaux positifs par type d'écriture :")
    print(erreurs["fp_par_type_ecriture"].to_string())
    print("\n10 faux positifs les mieux notés :")
    print(erreurs["fp_exemples"].to_string(index=False))
    print("\n=== Anomalies manquées, par type ===")
    print(erreurs["manquees_par_type"].to_string())
    print("\n10 anomalies manquées (les plus atypiques pour le modèle) :")
    print(erreurs["manquees_exemples"].to_string(index=False))


if __name__ == "__main__":
    main()