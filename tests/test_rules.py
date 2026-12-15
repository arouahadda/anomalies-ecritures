import numpy as np
import pandas as pd

from src import evaluate, features, rules


def _ecritures(**colonnes):
    """Mini tableau d'écritures ; chaque argument est la liste des valeurs d'une colonne."""
    n = len(next(iter(colonnes.values())))
    base = {
        "id_ecriture": [f"E-{i}" for i in range(n)],
        "date_comptable": ["2025-03-10"] * n,   # un lundi ordinaire
        "devise": ["MAD"] * n,
        "saisi_par": ["U01"] * n,
        "approuve_par": ["A01"] * n,
        "desequilibree": [0] * n,
        "ecart_ecriture": [0.0] * n,
        "jour_semaine": [0] * n,
        "est_ferie": [False] * n,
        "type_ecriture": ["facture_fournisseur"] * n,
        "montant_mad": [1000.0] * n,
        "montant_devise" : [1000.0] * n,
        "tiers": ["Fournisseur A"] * n,
        "compte_principal": ["6122"] * n,
    }
    base.update(colonnes)
    return pd.DataFrame(base)


def test_desequilibre_signale_avec_raison():
    e = _ecritures(desequilibree=[0, 1], ecart_ecriture=[0.0, -12.5])
    masque, raison = rules.regle_desequilibre(e)
    assert masque.tolist() == [False, True]
    assert "12.50" in raison.iloc[1] and raison.iloc[0] == ""


def test_separation_taches_absent_et_meme_personne():
    e = _ecritures(
        saisi_par=["U01", "U02", "U03"],
        approuve_par=["A01", None, "U03"],       # normale, approbateur absent, auto-approbation
    )
    masque, raison = rules.regle_separation_taches(e)
    assert masque.tolist() == [False, True, True]
    assert raison.iloc[1] == "Approbateur absent"
    assert "U03" in raison.iloc[2]


def test_weekend_ferie():
    e = _ecritures(
        date_comptable=["2025-03-10", "2025-03-15", "2025-05-01"],
        jour_semaine=[0, 5, 3],
        est_ferie=[False, False, True],
    )
    masque, raison = rules.regle_weekend_ferie(e)
    assert masque.tolist() == [False, True, True]
    assert "samedi" in raison.iloc[1] and "ferie" in raison.iloc[2]


def test_appliquer_regles_ajoute_colonnes_et_resume():
    e = _ecritures(desequilibree=[1, 0], ecart_ecriture=[5.0, 0.0], approuve_par=["A01", None], montant_devise=[1000.0, 2000.0])
    res = rules.appliquer_regles(e)
    assert {"regle_desequilibre", "raison_separation_taches", "nb_regles", "raisons"} <= set(res.columns)
    assert res["nb_regles"].tolist() == [1, 1]
    assert "Approbateur absent" in res["raisons"].iloc[1]


def test_type_ecriture_deduit_des_comptes():
    def ligne(ecr, compte, debit, credit):
        return {"id_ecriture": ecr, "id_ligne": "L-01", "date_comptable": "2025-03-10", "compte": compte,
                "debit": debit, "credit": credit, "devise": "MAD", "saisi_par": "U01", "approuve_par": "A01",
                "tiers": "T", "description": "d", "centre_de_cout": "ADM", "ecart_ecriture": 0.0,
                "desequilibree": 0, "montant_ecriture_mad": 100.0, "montant_ligne_mad": 100.0}
    lignes = pd.DataFrame([
        ligne("E-1", "6122", 100, 0), ligne("E-1", "4411", 0, 100),      # facture fournisseur
        ligne("E-2", "4411", 100, 0), ligne("E-2", "5141", 0, 100),      # règlement fournisseur
        ligne("E-3", "3421", 100, 0), ligne("E-3", "7111", 0, 100),      # facture client
    ])
    e = features.construire_ecritures(lignes).set_index("id_ecriture")
    assert e.loc["E-1", "type_ecriture"] == "facture_fournisseur"
    assert e.loc["E-2", "type_ecriture"] == "reglement_fournisseur"
    assert e.loc["E-3", "type_ecriture"] == "facture_client"
    assert e.loc["E-1", "compte_principal"] == "6122"


def test_seuil_juste_sous_le_seuil():
    e = _ecritures(montant_mad=[9500.0, 5000.0, 10500.0], tiers=["A", "B", "C"])
    masque, raison = rules.regle_seuil_approbation(e)
    assert masque.tolist() == [True, False, False]
    assert "juste sous le seuil" in raison.iloc[0]


def test_seuil_fractionnement_meme_fournisseur():
    e = _ecritures(
        montant_mad=[6000.0, 6000.0, 6000.0],
        tiers=["A", "A", "B"],
        date_comptable=["2025-03-10", "2025-03-12", "2025-03-11"],
    )
    masque, raison = rules.regle_seuil_approbation(e)
    assert masque.tolist() == [True, True, False]        # B n'a qu'une facture : pas de fractionnement
    assert "fractionnees" in raison.iloc[0]


def test_seuil_sans_resultat_ne_plante_pas():
    e = _ecritures(montant_mad=[100.0, 200.0])
    masque, raison = rules.regle_seuil_approbation(e, zone_basse=1.0, fragment_min=0.99)
    assert not masque.any() and (raison == "").all()


def test_montant_rond_exige_plusieurs_factures_chez_le_meme_fournisseur():
    # HT = 5 000 -> TTC = 6 000 ; trois chez A, une seule chez B
    e = _ecritures(montant_mad=[6000.0, 6000.0, 6000.0, 6000.0, 7123.45],
                   tiers=["A", "A", "A", "B", "A"])
    masque, raison = rules.regle_montant_rond(e)
    assert masque.tolist() == [True, True, True, False, False]
    assert "5000" in raison.iloc[0]


def test_montant_extreme_par_compte():
    rng = np.random.default_rng(0)
    montants = list(np.round(rng.lognormal(np.log(1000), 0.3, 40), 2)) + [100000.0]
    e = _ecritures(montant_mad=montants)
    masque, raison = rules.regle_montant_extreme(e)
    assert bool(masque.iloc[-1]) and int(masque.sum()) <= 3
    assert "6122" in raison.iloc[-1]

def test_paires_doublons_meme_montant_d_origine_meme_si_taux_different():
    e = _ecritures(
        tiers=["A", "A", "A"], devise=["EUR", "EUR", "EUR"],
        montant_devise=[500.0, 500.0, 700.0],
        montant_mad=[5400.0, 5290.0, 7560.0],            # taux différents : les montants MAD diffèrent
        date_comptable=["2025-03-10", "2025-03-13", "2025-03-12"],
    )
    paires = rules.paires_doublons(e, fenetre=5)
    assert len(paires) == 1
    assert paires.iloc[0]["id_avant"] == "E-0" and paires.iloc[0]["id_apres"] == "E-1"
    assert paires.iloc[0]["ecart_jours"] == 3


def test_regle_doublon_signale_la_plus_recente_avec_raison():
    e = _ecritures(tiers=["A", "A"], montant_devise=[900.0, 900.0],
                   date_comptable=["2025-03-10", "2025-03-12"])
    masque, raison = rules.regle_doublon(e, fenetre=5)
    assert masque.tolist() == [False, True]
    assert "E-0" in raison.iloc[1] and raison.iloc[0] == ""


def test_regle_doublon_hors_fenetre_ne_signale_rien():
    e = _ecritures(tiers=["A", "A"], montant_devise=[900.0, 900.0],
                   date_comptable=["2025-03-10", "2025-05-12"])
    masque, raison = rules.regle_doublon(e, fenetre=5)
    assert not masque.any() and (raison == "").all()


def test_evaluer_doublons_par_paires_et_original_rejete():
    e = _ecritures(tiers=["A", "A", "B", "B"], montant_devise=[900.0, 900.0, 50.0, 50.0],
                   date_comptable=["2025-03-10", "2025-03-12", "2025-03-10", "2025-03-12"])
    e["moitie"] = "evaluation"
    verite = pd.DataFrame({"id_ecriture": ["E-1", "E-9"], "anomalie": ["doublon", "doublon"],
                           "detail": ["copie de E-0", "copie de E-8"]})      # E-8 / E-9 absents de la base
    r = evaluate.evaluer_doublons(e, verite, fenetre=5, moitie="evaluation")
    assert r["paires_vraies"] == 1 and r["vrais_positifs"] == 1
    assert r["paires_detectees"] == 2 and r["precision"] == 0.5
    assert r["paires_non_evaluables"] == 1