import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from . import config

VARIABLES = ["log_montant", "z_montant", "jour_semaine", "freq_tiers", "nb_ecritures_user_jour"]

def construire_variables(e):
    """Variables du modele, une ligne par ecriture"""
    v = pd.DataFrame(index=e.index)
    logm = np.log1p(e["montant_mad"])

    groupe = e["type_ecriture"].astype(str) + ":" + e["compte_principal"].fillna("").astype(str)
    mediane = logm.groupby(groupe).transform("median")
    mad = (logm - mediane).abs().groupby(groupe).transform("median") * 1.4826
    v["log_montant"] = logm
    v["z_montant"] = ((logm - mediane) / mad.clip(lower=0.05)).clip(-10, 10)    

    v["jour_semaine"] = e["jour_semaine"].astype(float)
    v["freq_tiers"] = e.groupby("tiers")["id_ecriture"].transform("count") / len(e)
    v["nb_ecritures_user_jour"] = (
        e.groupby(["saisi_par", "date_comptable"])["id_ecriture"].transform("count").astype(float)
    )
    return v[VARIABLES]

def ajouter_modele(resultat):
    """Ajoute les variables, le score du modele (plus haut = plus atypique), son rond percentile et le score de risque combine = nombre de regles declenchees + percentile du modele."""
    v = construire_variables(resultat)
    modele = IsolationForest(n_estimators=config.N_ARBRES, random_state=config.SEED)
    modele.fit(v)                                   
    out = resultat.copy()
    for c in VARIABLES:
        out[c] = v[c]
    out["score_modele"] = -modele.score_samples(v)
    out["pct_modele"] = out["score_modele"].rank(pct=True)
    out["score_risque"] = out["nb_regles"] + 0.999 * out["pct_modele"] 
    return out

def signal_modele(resultat, q):
    """Le modele signale les q % d'ecritures les plus atypiques."""
    return resultat["pct_modele"] >= 1 - q

def signal_combine(resultat, q):
    """Combinaison : au moins une regle, OU parmi les q % les plus atypiques pour le modele."""
    return (resultat["nb_regles"] > 0) | signal_modele(resultat, q)