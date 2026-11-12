import pandas as pd

from src import validate

PLAN = pd.DataFrame({
    "compte": ["6122", "3455", "4411"],
    "libelle_compte": ["Achats", "TVA", "Fournisseurs"],
    "classe": ["6", "3", "4"],
})


def _ligne(**kw):
    base = {
        "id_ecriture": "E-1", "id_ligne": "L-01", "date_comptable": "2025-03-10",
        "compte": "6122", "libelle_compte": "Achats", "debit": "100.00", "credit": "0.00",
        "devise": "MAD", "saisi_par": "U01", "approuve_par": "A01",
        "tiers": "Fournisseur", "description": "Achat", "centre_de_cout": "ADM",
    }
    base.update(kw)
    return base


def _ecriture(**override_premiere_ligne):
    """Écriture équilibrée de 2 lignes ; les options modifient la première ligne."""
    l1 = _ligne(id_ligne="L-01", compte="6122", debit="100.00", credit="0.00")
    l1.update(override_premiere_ligne)
    l2 = _ligne(id_ligne="L-02", compte="4411", debit="0.00", credit="100.00")
    return pd.DataFrame([l1, l2])


def test_ecriture_valide_est_acceptee():
    valides, rejets = validate.valider_lignes(_ecriture(), PLAN)
    assert len(valides) == 2 and rejets.empty


def test_ligne_sans_date_rejette_toute_l_ecriture():
    valides, rejets = validate.valider_lignes(_ecriture(date_comptable=""), PLAN)
    assert valides.empty
    assert len(rejets) == 2
    assert "champ_obligatoire_vide" in rejets["motif_rejet"].iloc[0]
    assert (rejets["motif_rejet"] == "autre_ligne_invalide").sum() == 1


def test_devise_inconnue_est_rejetee():
    _, rejets = validate.valider_lignes(_ecriture(devise="XXX"), PLAN)
    assert "devise_inconnue" in rejets["motif_rejet"].iloc[0]


def test_compte_hors_plan_est_rejete():
    _, rejets = validate.valider_lignes(_ecriture(compte="9999"), PLAN)
    assert "compte_inconnu" in rejets["motif_rejet"].iloc[0]


def test_date_mal_formatee_est_rejetee():
    for mauvaise in ["10/03/2025", "2025-13-10", "n/a"]:
        valides, rejets = validate.valider_lignes(_ecriture(date_comptable=mauvaise), PLAN)
        assert valides.empty, mauvaise
        assert "date_invalide" in rejets["motif_rejet"].iloc[0]


def test_desequilibre_est_signale_et_non_rejete():
    df = _ecriture()
    df.loc[1, "credit"] = "90.00"
    valides, rejets = validate.valider_lignes(df, PLAN)
    assert len(valides) == 2 and rejets.empty
    signale = validate.signaler_desequilibres(valides)
    assert signale["desequilibree"].tolist() == [1, 1]
    assert signale["ecart_ecriture"].iloc[0] == 10.0


def test_approbateur_absent_est_accepte():
    df = _ecriture()
    df["approuve_par"] = ""
    valides, rejets = validate.valider_lignes(df, PLAN)
    assert len(valides) == 2 and rejets.empty


def test_cle_dupliquee_est_rejetee():
    df = pd.concat([_ecriture(), _ecriture()], ignore_index=True)
    valides, rejets = validate.valider_lignes(df, PLAN)
    assert valides.empty
    assert rejets["motif_rejet"].str.contains("cle_dupliquee").all()