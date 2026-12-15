import pandas as pd
import numpy as np
from . import config

JOURS = {5: "samedi", 6: "dimanche"}

def _fmt(serie, motif="{:.2f}"):
    """Formate une serie numeique en texte (fonctionne aussi quand la serie est vide)"""
    return serie.map(lambda x:motif.format(x)).astype(str)

def _vide(serie):
    return serie.isna() | (serie.fillna("").astype(str).str.strip() == "")

def regle_desequilibre(e):
    masque = e["desequilibree"] == 1 
    ecart = e["ecart_ecriture"].abs().map(lambda x: f"{x:.2f}")
    raison = "Debit et credit differents : ecart de " + ecart + " " + e["devise"]
    return masque, raison.where(masque, "")

def regle_separation_taches(e):
    absent = _vide(e["approuve_par"])
    meme = ~absent & (e["approuve_par"] == e["saisi_par"])
    raison = pd.Series("", index=e.index)
    raison[absent] = "Approbateur absent"
    raison[meme] = "Saisie et approbation par la meme personne (" + e.loc[meme, "saisi_par"] + ")"

    return absent | meme, raison

def regle_weekend_ferie(e):
    weekend = e["jour_semaine"] >= 5
    ferie = e["est_ferie"] & ~weekend
    raison = pd.Series("", index=e.index)
    raison[weekend] = ("Ecriture un " + e.loc[weekend, "jour_semaine"].map(JOURS)
                       + " (" + e.loc[weekend, "date_comptable"] + ")")
    raison[ferie] = "Ecriture un jour ferie (" + e.loc[ferie, "date_comptable"] + ")"
    return weekend | ferie, raison

def _facture_fournisseur(e):
    return e["type_ecriture"] == "facture_fournisseur"

def regle_seuil_approbation(e, zone_basse=None, fenetre=None, fragment_min=None):
    """Montant juste sous le seuil d'approbation, ou factures fractionnees d'un meme fournisseur."""
    seuil = config.SEUIL_APPROBATION
    zone_basse = config.SEUIL_ZONE_BASSE if zone_basse is None else zone_basse
    fenetre = config.FENETRE_FRACTIONNEMENT_JOURS if fenetre is None else fenetre
    fragment_min = config.FRAGMENT_MIN if fragment_min is None else fragment_min

    fact = _facture_fournisseur(e)
    montant = e["montant_mad"]

    # 1. Montant unique juste sous le seuil
    juste_sous = fact & (montant >= zone_basse * seuil) & (montant < seuil)

    # 2. Fractionnement : au moins 2 facts sous le seuil, d'un meme fournisseur, dans une fenetre courte, dont la somme depasse le seuil
    frac = pd.Series(False, index=e.index)
    raison_frac = pd.Series("", index=e.index)
    candidats = e[fact & (montant < seuil) & (montant >= fragment_min * seuil)]
    dates_cand = pd.to_datetime(candidats["date_comptable"])
    largeur = np.timedelta64(int(fenetre), "D")
    for tiers, g in candidats.groupby("tiers"):
        g = g.assign(_date=dates_cand[g.index]).sort_values("_date")
        dates, montants, index = g["_date"].to_numpy(), g["montant_mad"].to_numpy(), g.index.to_numpy()
        n = len(g)
        for i in range(n):
            j = i
            while j + 1 < n and dates[j + 1] - dates[i] <= largeur:
                j +=1
            if j > i and montants[i:j + 1].sum() > seuil:
                total = montants[i:j + 1].sum()
                jours = int((dates[j] - dates[i]) / np.timedelta64(1, "D"))
                texte =  (f"Factures fractionnees : {j - i + 1} factures de {tiers} en {jours} jour(s), "
                          f"total {total:.2f} MAD (superieur au seuil de {seuil})")
                for k in index[i:j+1]:
                    if not frac[k]:
                        raison_frac[k] = texte
                    frac[k] = True

    raison = pd.Series("", index=e.index)
    raison[frac] = raison_frac[frac]
    raison[juste_sous] = ("Montant juste sous le seuil d'approbation : "  + _fmt(montant[juste_sous]) + f" MAD (seuil {seuil})")
    return juste_sous | frac, raison

def regle_montant_rond(e, min_par_fournisseur=None):
    """Montant HT rond (multip;e de 1 000) repete chez un meme fournisseur"""
    minimum = config.RONDS_MIN_PAR_FOURNISSEUR if min_par_fournisseur is None else min_par_fournisseur
    fact = _facture_fournisseur(e) & (e["devise" ] == "MAD")
    ht = e["montant_mad"] / (1 + config.TVA)
    rond = fact & (ht >= 1000) & ((ht - (ht / 1000).round() * 1000).abs() < 0.01)
    nb = rond.groupby(e["tiers"]).transform("sum")
    masque = rond & (nb >= minimum)
    raison = ("Montant HT rond (" + ht[masque].round(0).astype(int).astype(str) + " MAD), "
               + nb[masque].astype(int).astype(str) + " factures rondes chez " + e.loc[masque, "tiers"])
    return masque, raison.reindex(e.index).fillna("")

def regle_montant_extreme(e, z_seuil=None):
    """Montant anormalement eleve pour son compte (z-score robuste sur le log du montant)"""
    z_seuil = config.Z_EXTREME if z_seuil is None else z_seuil
    fact = _facture_fournisseur(e) & e["compte_principal"].notna()
    logm = np.log(e["montant_mad"].where(fact))
    par_compte = e["compte_principal"]
    mediane = logm.groupby(par_compte).transform("median")
    mad = (logm - mediane).abs().groupby(par_compte).transform("median") * 1.4826
    z = (logm - mediane) / mad.replace(0, np.nan)
    masque = fact & (z > z_seuil)
    facteur = np.exp(logm - mediane)
    raison = ("Montant extreme pour le compte " +e.loc[masque, "compte_principal"] + " : "
              + _fmt(e.loc[masque, "montant_mad"]) + " MAD, soit "
              + _fmt(facteur[masque], "{:.1f}") + " fois la mediane du compte")
    return masque.fillna(False), raison.reindex(e.index).fillna("")

def paires_doublons(e, fenetre=None):
    """Paires de factures fournisseurs de meme tiers, meme devise et meme montant d'origine, a au plus `fenetre` jours."""
    fenetre = config.FENETRE_DOUBLONS_JOURS if fenetre is None else fenetre
    fact = e[_facture_fournisseur(e)].copy()
    fact["_date"] = pd.to_datetime(fact["date_comptable"])
    fact["_montant"] = fact["montant_devise"].round(2)
    fact = fact.sort_values(["tiers", "devise", "_montant", "_date", "id_ecriture"])
    suivante = fact.groupby(["tiers", "devise", "_montant"])[["id_ecriture", "_date"]].shift(-1)
    paires = pd.DataFrame({
        "id_avant": fact["id_ecriture"],
        "id_apres": suivante["id_ecriture"],
        "ecart_jours": (suivante["_date"] - fact["_date"]).dt.days,
    }).dropna()
    return paires[paires["ecart_jours"] <= fenetre].reset_index(drop=True)

def regle_doublon(e, fenetre=None):
    """Signale, dans chaque paire de doublons probable, l'ecritures la plus recentes"""
    paires = paires_doublons(e, fenetre)
    texte = ("Doublon probable de " + paires["id_avant"] + "(meme fournisseur, meme montant,"
             + paires["ecart_jours"].astype(int).astype(str) + " jour(s) d'ecart)")
    raison = e["id_ecriture"].map(dict(zip(paires["id_apres"], texte))).astype(object).fillna("")
    return e["id_ecriture"].isin(paires["id_apres"]), raison

REGLES = {
    "desequilibre" : regle_desequilibre,
    "separation_taches" : regle_separation_taches,
    "weekend_ferie" : regle_weekend_ferie,
    "seuil_approbation" : regle_seuil_approbation,
    "montant_rond" : regle_montant_rond,
    "montant_extreme" : regle_montant_extreme,
    "doublon": regle_doublon,
}

def appliquer_regles(ecritures, regles=None):
    """Ajoute pour chaque regle 2 colonnes: celle du nom (bool), et l'autre de la raison (texte), puis un resume"""
    regles = REGLES if regles is None else regles
    resultats = ecritures.copy()

    for nom, fonction in regles.items():
        masque, raison = fonction(resultats)
        resultats[f"regle_{nom}"] = masque.astype(bool)
        resultats[f"raison_{nom}"] = raison

    cols_regles = [f"regle_{nom}" for nom in regles]
    cols_raisons = [f"raison_{nom}" for nom in regles]
    resultats["nb_regles"] = resultats[cols_regles].sum(axis=1)
    resultats["raisons"] = resultats[cols_raisons].apply(lambda ligne: " | ".join(r for r in ligne if r), axis = 1)
    return resultats