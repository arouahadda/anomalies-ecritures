import itertools
import logging

import pandas as pd

from . import evaluate, features, rules

logger = logging.getLogger(__name__)


def grille(base, fonction, type_anomalie, verite, moitie="calibration", **parametres):
    """Evalue la regle pour chaque combinaison de parametres ; renvoie precision, rappel, F1."""
    base = base.copy()
    base["type_verite"] = base["id_ecriture"].map(verite.set_index("id_ecriture")["anomalie"])
    cible = base["moitie"] == moitie
    du_type = (base["type_verite"] == type_anomalie) & cible
    noms = list(parametres)
    lignes = []
    for valeurs in itertools.product(*parametres.values()):
        masque, _ = fonction(base, **dict(zip(noms, valeurs)))
        signale = masque & cible
        vp = int((signale & du_type).sum())
        n_sig, n_vrai = int(signale.sum()), int(du_type.sum())
        precision = vp / n_sig if n_sig else 0.0
        rappel = vp / n_vrai if n_vrai else 0.0
        f1 = 2 * precision * rappel / (precision + rappel) if precision + rappel else 0.0
        lignes.append({**dict(zip(noms, valeurs)), "n_signalees": n_sig, "precision": round(precision, 3),
                       "rappel": round(rappel, 3), "f1": round(f1, 3)})
    return pd.DataFrame(lignes).sort_values("f1", ascending=False)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    pd.set_option("display.width", 200)

    base = features.charger_ecritures()
    base["moitie"] = evaluate.affecter_moitie(base)
    verite = evaluate.charger_verite()

    print("\n=== seuil_approbation : zone, fenêtre de fractionnement, taille minimale d'un fragment ===")
    print(grille(base, rules.regle_seuil_approbation, "seuil_approbation", verite,
                 zone_basse=[0.90, 0.95], fenetre=[2, 3, 5],
                 fragment_min=[0.2, 0.35, 0.5, 0.6, 0.7]).head(10).to_string(index=False))

    print("\n=== montant_rond : nombre minimal de factures rondes chez un fournisseur ===")
    print(grille(base, rules.regle_montant_rond, "montant_rond", verite,
                 min_par_fournisseur=[1, 2, 3, 5, 8]).to_string(index=False))

    print("\n=== montant_extreme : seuil du z-score robuste ===")
    print(grille(base, rules.regle_montant_extreme, "montant_extreme", verite,
                 z_seuil=[2.5, 3.0, 3.5, 4.0, 5.0]).to_string(index=False))

    print("\n=== doublon : fenetre (jours), evalue par paires ===")
    lignes = []
    for fenetre in [0, 1, 2, 3, 5, 7, 10]:
        r = evaluate.evaluer_doublons(base, verite, fenetre=fenetre, moitie="calibration")
        lignes.append({"fenetre": fenetre, **r})
    print(pd.DataFrame(lignes).to_string(index=False))


if __name__ == "__main__":
    main()