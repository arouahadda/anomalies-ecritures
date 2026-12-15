import numpy as np
import pandas as pd

CHIFFRES = np.arange(1, 10)
ATTENDU =  np.log10(1 + 1 / CHIFFRES)
CHI2_CRITIQUE_5PCT = 15.507
MIN_ECHANTILLON = 100
MIN_ORDRES_GRANDEURS = 2

def premiers_chiffres(montants):
    """Premier chiffre significatif de chaque montant non nul"""
    m = np.abs(np.asarray(montants, dtype=float))
    m = m[m > 0]
    return np.array([int(f"{x:e}"[0]) for x in m], dtype=int)

def distribution(chiffres):
    """Frequences observees des chiffres 1 a 9."""
    comptes  = np.array([(chiffres == d).sum() for d in CHIFFRES], dtype=float)
    return comptes / comptes.sum() if comptes.sum() else comptes

def ecart_absolu_moyen(observe):
    return float(np.mean(np.abs(observe - ATTENDU)))

def conformite_nigrini(mad):
    """Seuils de Nigrini pour le premier chiffre"""
    if mad < 0.006:
        return "conformite forte"
    if mad < 0.012:
        return "conformite acceptable"
    if mad < 0.015:
        return "conformite limite"
    return "non conforme"

def tester_groupe(montants):
    """Resultat du texte pour un groupe de montants"""
    chiffres = premiers_chiffres(montants)
    n = len(chiffres)
    observe = distribution(chiffres)
    mad = ecart_absolu_moyen(observe) if n else np.nan
    chi2 = float(n * np.sum((observe - ATTENDU) ** 2 / ATTENDU)) if n else np.nan
    m = np.abs(np.asarray(montants, dtype=float))
    m = m[m > 0]
    etendue = float(np.log10(m.max() / m.min()))if n else 0.0
    applicable = bool(n >= MIN_ECHANTILLON and etendue >= MIN_ORDRES_GRANDEURS)
    if n < MIN_ECHANTILLON:
        conclusion = "echantillon insuffisant"
    elif etendue < MIN_ORDRES_GRANDEURS:
        conclusion = "non applicable (montants trop resserres)"
    else:
        conclusion = conformite_nigrini(mad)
    return {"n": n, "mad": round(mad, 4) if n else np.nan, "chi2": round(chi2, 1) if n else np.nan,
            "rejet_chi2": bool(chi2 > CHI2_CRITIQUE_5PCT) if n else False,
            "etendue_ordres": round(etendue, 2), "applicable": applicable, "conclusion": conclusion,
            "mad_brut": conformite_nigrini(mad) if n else ""}

def tableau_par_groupe(ecritures, colonne, types=("facture_fournisseur",)):
    """Test de Benford pour chaque valeur de `colonne` (compte_principal ou tiers)"""
    df = ecritures[ecritures["type_ecriture"].isin(types) & ecritures[colonne].notna()]
    lignes = [{"groupe": groupe, **tester_groupe(g["montant_mad"].to_numpy())}
              for groupe, g in df.groupby(colonne)]
    return pd.DataFrame(lignes).sort_values("mad", ascending=False).reset_index(drop=True)

def distribution_globale(ecritures, types=("facture_fournisseur", "facture_client")):
    """Distribution observee contre attendue (pour le tableau de bord Power BI)"""
    df = ecritures[ecritures["type_ecriture"].isin(types)]
    observe = distribution(premiers_chiffres(df["montant_mad"].to_numpy()))
    return pd.DataFrame({"chiffre": CHIFFRES, 
                         "attendu": ATTENDU.round(4), 
                         "observe": observe.round(4), 
                         "ecart": (observe - ATTENDU).round(4)})
