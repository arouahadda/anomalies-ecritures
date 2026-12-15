import numpy as np
import pandas as pd

from src import evaluate, model


def _ecritures(n=300, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({
        "id_ecriture": [f"E-{i:03d}" for i in range(n)],
        "type_ecriture": "facture_fournisseur",
        "compte_principal": rng.choice(["6122", "6125"], n),
        "montant_mad": rng.lognormal(7, 0.5, n),
        "jour_semaine": rng.integers(0, 5, n),
        "tiers": rng.choice(["A", "B", "C"], n),
        "saisi_par": rng.choice(["U01", "U02"], n),
        "date_comptable": rng.choice(["2025-03-10", "2025-03-11", "2025-03-12"], n),
        "nb_regles": 0,
    })


def test_variables_sans_valeur_manquante_et_compte_utilisateur_jour():
    e = _ecritures()
    v = model.construire_variables(e)
    assert list(v.columns) == model.VARIABLES and not v.isna().any().any()
    attendu = e.groupby(["saisi_par", "date_comptable"])["id_ecriture"].transform("count")
    assert (v["nb_ecritures_user_jour"] == attendu).all()


def test_modele_reproductible_et_montant_extreme_mieux_note():
    e = _ecritures()
    e.loc[0, "montant_mad"] = 5_000_000.0                       # une valeur très extrême
    a, b = model.ajouter_modele(e), model.ajouter_modele(e)
    assert np.allclose(a["score_modele"], b["score_modele"])    # même graine : mêmes scores
    assert a.loc[0, "pct_modele"] >= 0.99


def test_score_risque_le_nombre_de_regles_domine():
    e = _ecritures()
    e.loc[1, "nb_regles"] = 1
    r = model.ajouter_modele(e)
    atypique_sans_regle = r["score_risque"][r["nb_regles"] == 0].max()
    assert r.loc[1, "score_risque"] >= 1 > atypique_sans_regle


def _jeu_methodes():
    df = pd.DataFrame({
        "id_ecriture": [f"E-{i}" for i in range(10)], "moitie": "evaluation",
        "nb_regles": [1, 1, 0, 0, 0, 0, 0, 0, 0, 0],
        "pct_modele": [0.5, 0.5, 0.99, 0.1, 0.1, 0.995, 0.1, 0.1, 0.1, 0.1],
    })
    df["score_modele"] = df["pct_modele"]
    df["score_risque"] = df["nb_regles"] + 0.999 * df["pct_modele"]
    verite = pd.DataFrame({"id_ecriture": ["E-0", "E-1", "E-2"], "anomalie": ["a", "b", "c"], "detail": None})
    return df, verite


def test_evaluer_methodes_et_apport_du_modele():
    df, verite = _jeu_methodes()
    t = evaluate.evaluer_methodes(df, verite, q=0.02).set_index("methode")
    assert t.loc["regles", "precision"] == 1.0 and abs(t.loc["regles", "rappel"] - 0.667) < 0.001
    assert t.loc["combine", "rappel"] == 1.0 and t.loc["combine", "precision"] == 0.75
    apport = evaluate.apport_modele(df, verite, q=0.02)
    assert apport == {"anomalies_ajoutees_par_le_modele": 1, "fausses_alertes_ajoutees_par_le_modele": 1}