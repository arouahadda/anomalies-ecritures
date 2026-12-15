import logging

import pandas as pd

from . import config, evaluate, rules, features, benford

logger = logging.getLogger(__name__)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 20)

    ecritures = features.charger_ecritures()
    resultat = rules.appliquer_regles(ecritures)
    resultat["moitie"] = evaluate.affecter_moitie(resultat)
    verite = evaluate.charger_verite()

    print("\nTypes d'ecritures deduits des comptes :")
    print(resultat["type_ecriture"].value_counts().to_string())

    for moitie in ("calibration", "evaluation"):
        n = int((resultat["moitie"] == moitie).sum())
        print(f"\n====== Moitie « {moitie} » ({n}  ecritures) ======")
        print(evaluate.evaluer_regles(resultat, verite, moitie).to_string(index=False))

    par_type, global_ = evaluate.evaluer_global(resultat, verite, "evaluation")
    print("\nDoublons, evaluees par paires(copie, original) :")
    for moitie in ("calibration", "evaluation"):
        print(f"    {moitie} :", evaluate.evaluer_doublons(resultat, verite, moitie=moitie))
    print("\nRappel par type d'anomalie, toutes regles confondues (moitie evaluation) :")
    print(par_type.to_string(index=False))
    print("Global(moitie evaluation) :", global_)

    print("\n === Benford (premier chiffre, montans en MAD) ===")
    print("Distribution globale des factures :")
    print(benford.distribution_globale(ecritures).to_string(index=False))
    par_compte = benford.tableau_par_groupe(ecritures, "compte_principal")
    print("\nPar compte :")
    print(par_compte[["groupe", "n", "mad", "chi2", "rejet_chi2", "etendue_ordres", "conclusion"]]
      .to_string(index=False))
    par_forunisseur = benford.tableau_par_groupe(ecritures, "tiers")
    print("\nPar fournisseur, conclusions :")
    print(par_forunisseur["conclusion"].value_counts().to_string())
    print("Benford retrouve-t-il les fournisseurs aux montants ronds ?", evaluate.evaluer_benford_fournisseurs(par_forunisseur, ecritures, verite))

    print("\nExemples de raisons lsibles :")
    for nom in rules.REGLES:
        ex = resultat.loc[resultat[f"regle_{nom}"], ["id_ecriture", f"raison_{nom}"]].head(3)
        for _, ligne in ex.iterrows():
            print(f"    [{nom}] {ligne['id_ecriture']} : {ligne[f'raison_{nom}']}")


if __name__ == "__main__":
    main()
