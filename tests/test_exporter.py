import pandas as pd

from src import config, exporter


def _resultat():
    return pd.DataFrame({
        "id_ecriture": ["E-0", "E-1", "E-2", "E-3"],
        "date_comptable": ["2025-03-10"] * 4, "type_ecriture": "facture_fournisseur", "tiers": "A",
        "devise": "MAD", "montant_mad": [100.0, 200.0, 300.0, 400.0], "montant_devise": [100.0, 200.0, 300.0, 400.0],
        "compte_principal": "6122", "centre_de_cout": "ADM", "saisi_par": "U01", "approuve_par": "A01",
        "description": "d",
        "regle_x": [True, False, False, True], "nb_regles": [1, 0, 0, 1],
        "raisons": ["R", "", "", "R"],
        "score_modele": [0.5, 0.9, 0.4, 0.9], "pct_modele": [0.5, 0.995, 0.4, 0.995],
        "score_risque": [1.5, 0.99, 0.4, 1.99],
    })


def test_table_ecritures_signal_motifs_et_aucune_verite():
    t = exporter.table_ecritures(_resultat(), q=0.01)
    assert t["signalee"].tolist() == [1, 1, 0, 1]
    assert t["source_signal"].tolist() == ["règle", "modèle", "aucun", "règle + modèle"]
    assert t.loc[1, "motifs"].startswith("Parmi") and not t.loc[1, "motifs"].startswith(" |")
    assert t.loc[3, "motifs"].startswith("R | Parmi")
    assert not [c for c in t.columns if "verite" in c or c == "anomalie"]


def test_dim_calendrier_couvre_l_exercice():
    c = exporter.dim_calendrier()
    assert len(c) == 365 and c["est_weekend"].sum() == 104
    assert c["est_ferie"].sum() == len(set(config.JOURS_FERIES))


def test_dim_utilisateurs_roles():
    u = exporter.dim_utilisateurs(pd.DataFrame({"saisi_par": ["U01", "U02"], "approuve_par": ["A01", None]}))
    assert dict(zip(u["id_utilisateur"], u["role"])) == {"A01": "Approbateur", "U01": "Saisie", "U02": "Saisie"}

def test_table_signalements_une_ligne_par_ecriture_et_signal():
    r = _resultat()
    r["raison_x"] = ["motif R", "", "", "motif R"]
    s = exporter.table_signalements(r, q=0.01)
    assert sorted(zip(s["id_ecriture"], s["signal"])) == [("E-0", "x"), ("E-1", "modele"), ("E-3", "modele"), ("E-3", "x")]
    assert s.loc[s["signal"] == "x", "raison"].tolist() == ["motif R", "motif R"]