import numpy as np
import pandas as pd

from src import benford

def test_premiers_chiffres():
    assert benford.premiers_chiffres([123, 0.045, 9.99, 1000, 50000.5, 0, -7.2]).tolist() == [1, 4, 9, 1, 5, 7]


def test_echantillon_conforme_a_benford():
    rng = np.random.default_rng(0)
    montants = 10 ** rng.uniform(0, 4, 20000)          # log-uniforme : suit exactement Benford
    r = benford.tester_groupe(montants)
    assert r["mad"] < 0.006 and r["conclusion"] == "conformite forte" and r["applicable"]


def test_montants_resserres_non_applicable():
    rng = np.random.default_rng(0)
    montants = rng.uniform(5000, 5999, 500)            # que des « 5 » : Benford n'a pas de sens ici
    r = benford.tester_groupe(montants)
    assert r["mad"] > 0.015 and not r["applicable"]
    assert r["conclusion"].startswith("non applicable")


def test_petit_echantillon_signale():
    r = benford.tester_groupe([100.0, 200.0, 300.0])
    assert r["conclusion"] == "echantillon insuffisant" and not r["applicable"]


def test_tableau_par_groupe_et_distribution_globale():
    rng = np.random.default_rng(1)
    montants = 10 ** rng.uniform(0, 4, 300)
    e = pd.DataFrame({"type_ecriture": "facture_fournisseur", "montant_mad": montants,
                      "compte_principal": ["6122"] * 300, "tiers": ["A"] * 150 + ["B"] * 150})
    t = benford.tableau_par_groupe(e, "tiers")
    assert set(t["groupe"]) == {"A", "B"} and (t["n"] == 150).all()
    d = benford.distribution_globale(e)
    assert len(d) == 9 and abs(d["observe"].sum() - 1) < 0.01