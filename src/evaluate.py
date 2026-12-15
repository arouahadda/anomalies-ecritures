import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from . import config, rules, model

def charger_verite():
    return pd.read_csv(config.FICHIER_VERITE, dtype=str)[["id_ecriture", "anomalie", "detail"]]

def affecter_moitie(ecritures):
    """Separer les ecritures en 2 moities (calibration et evaluation)"""
    ids = np.sort(ecritures["id_ecriture"].to_numpy())
    rng = np.random.default_rng(config.SEED + 1)
    rng.shuffle(ids)
    calibration = set(ids[: len(ids) // 2])
    return np.where(ecritures["id_ecriture"].isin(calibration), "calibration", "evaluation")

def _ratio(num, den):
    return round(num / den, 3) if den else np.nan

def evaluer_regles(resultat, verite, moitie="evaluation"):
    """Precision et rappel de chaque regle, sur une moitie des ecritures"""
    df = resultat[resultat["moitie"] == moitie].copy()
    df["type_verite"] = df["id_ecriture"].map(verite.set_index("id_ecriture")["anomalie"])

    lignes = []
    for col in [c for c in df.columns if c.startswith("regle_")]:
        nom = col[len("regle_"):]
        signale = df[col]
        du_type = df["type_verite"] == nom
        vp = int((signale & du_type).sum())
        lignes.append({
            "regle": nom,
            "n_verite": int(du_type.sum()),
            "n_signalees": int(signale.sum()),
            "vrais_positifs": vp,
            "precision":_ratio(vp, int(signale.sum())),
            "rappel":_ratio(vp, int(du_type.sum())),
            "fp_ecritures_normales": int((signale & df["type_verite"].isna()).sum()),
            "fp_autre_type_anomalie": int((signale & df["type_verite"].notna() & ~du_type).sum()),
        })

    return pd.DataFrame(lignes)

def evaluer_global(resultat, verite, moitie="evaluation"):
    """Rappel par type d'anomalie (au moins une regles) et precision/rappel globaux"""
    df = resultat[resultat["moitie"] == moitie].copy()
    df["type_verite"] = df["id_ecriture"].map(verite.set_index("id_ecriture")["anomalie"])
    df["signalee"] = df["nb_regles"] > 0

    par_type = (df[df["type_verite"].notna()]
                .groupby("type_verite")["signalee"].agg(n_verite="count", n_signalees="sum"))
    par_type["rappel"] = (par_type["n_signalees"] / par_type["n_verite"]).round(3)

    vp = int((df["signalee"] & df["type_verite"].notna()).sum())
    global_ = {
        "ecritures_signalees" : int(df["signalee"].sum()),
        "anomalies_reelles" : int(df["type_verite"].notna().sum()),
        "vrais_positifs" : vp,
        "precision": _ratio(vp, int(df["signalee"].sum())),
        "rappel": _ratio(vp, int(df["type_verite"].notna().sum()))
    }

    return par_type.reset_index(), global_

def evaluer_doublons(ecritures, verite, fenetre=None, moitie="evaluation"):
    """Évaluation AU NIVEAU DES PAIRES : la vérité ne note que la copie, mais l'auditeur compare
    la copie et l'original. Une paire détectée est juste si elle correspond à (copie, original).
    La moitié d'une paire est celle de son plus petit identifiant (même choix des deux côtés)."""
    moitie_de = dict(zip(ecritures["id_ecriture"], ecritures["moitie"]))
    paires = rules.paires_doublons(ecritures, fenetre)
    detectees = {frozenset(p) for p in zip(paires["id_avant"], paires["id_apres"])
                 if moitie_de[min(p)] == moitie}

    d = verite[verite["anomalie"] == "doublon"]
    originaux = d["detail"].str.extract(r"(E-\d+)")[0]       
    vraies, exemples = set(), []
    sans_detail = copie_absente = original_absent = 0
    for copie, original in zip(d["id_ecriture"], originaux):
        if pd.isna(original):
            sans_detail += 1                         # la colonne `detail` n'est pas remplie
        elif copie not in moitie_de:
            copie_absente += 1                       # la copie n'est pas dans la base : fichiers désynchronisés
        elif original not in moitie_de:
            original_absent += 1                     # identifiant d'original introuvable dans la base
            exemples.append(f"{copie} -> {original!r}")        # ce que contient réellement `detail`
        elif moitie_de[min(copie, original)] == moitie:
            vraies.add(frozenset((copie, original)))

    vp = len(detectees & vraies)
    return {"paires_vraies": len(vraies), "paires_detectees": len(detectees), "vrais_positifs": vp,
            "precision": _ratio(vp, len(detectees)), "rappel": _ratio(vp, len(vraies)),
            "paires_non_evaluables": sans_detail + copie_absente + original_absent,
            "dont_sans_detail": sans_detail, "dont_copie_absente": copie_absente,
            "dont_original_introuvable": original_absent,
            "exemples_original_introuvable": exemples[:3]}

def evaluer_benford_fournisseurs(tableau_fournisseurs, ecritures, verite, minimum=100):
    """Benford est un test de GROUPE : on ne peut pas le noter ecriture"""
    types = verite.set_index("id_ecriture")["anomalie"]
    ronds = ecritures[ecritures["id_ecriture"].map(types) == "montant_rond"]
    cibles = set(ronds["tiers"])
    classes = tableau_fournisseurs[tableau_fournisseurs["n"] >= minimum].reset_index(drop=True)
    classes["rang"] = classes.index + 1
    cibles_presentes = classes[classes["groupe"].isin(cibles)]
    k = len(cibles)
    top_k = set(classes.head(k)["groupe"])
    return{"fournisseurs_cibles": k, 
           "fournisseurs_classes": len(classes),
           "cibles_assez_d_ecritures": len(cibles_presentes),
           "cibles_dans_le_top_k": len(cibles & top_k),
           "rangs_des_cibles": sorted(cibles_presentes["rang"].tolist())}

def _signaux(df, q):
    """Pour chaque methode : (masque des ecritures signalees, score continu pour la PR-AUC)."""
    return {
        "regles": (df["nb_regles"] > 0, df["nb_regles"]),
        "modele": (model.signal_modele(df, q), df["score_modele"]),
        "combine": (model.signal_combine(df, q), df["score_risque"]),
    }


def evaluer_methodes(resultat, verite, q, moitie="evaluation"):
    """Precision, rappel, F1 et PR-AUC (« anomalie » = n'importe quel type) pour chaque methode."""
    df = resultat[resultat["moitie"] == moitie]
    vrai = df["id_ecriture"].map(verite.set_index("id_ecriture")["anomalie"]).notna()
    lignes = []
    for nom, (masque, score) in _signaux(df, q).items():
        vp = int((masque & vrai).sum())
        n_sig, n_vrai = int(masque.sum()), int(vrai.sum())
        precision, rappel = (vp / n_sig if n_sig else 0.0), (vp / n_vrai if n_vrai else 0.0)
        f1 = 2 * precision * rappel / (precision + rappel) if precision + rappel else 0.0
        lignes.append({"methode": nom, "n_signalees": n_sig, "vrais_positifs": vp,
                       "precision": round(precision, 3), "rappel": round(rappel, 3), "f1": round(f1, 3),
                       "pr_auc": round(float(average_precision_score(vrai, score)), 3)})
    return pd.DataFrame(lignes)


def rappel_par_type_methodes(resultat, verite, q, moitie="evaluation"):
    """Rappel de chaque methode pour chaque type d'anomalie."""
    df = resultat[resultat["moitie"] == moitie].copy()
    df["type_verite"] = df["id_ecriture"].map(verite.set_index("id_ecriture")["anomalie"])
    sig = _signaux(df, q)
    lignes = []
    for type_anomalie, g in df[df["type_verite"].notna()].groupby("type_verite"):
        ligne = {"type_anomalie": type_anomalie, "n_verite": len(g)}
        for nom, (masque, _) in sig.items():
            ligne[f"rappel_{nom}"] = round(float(masque[g.index].mean()), 3)
        lignes.append(ligne)
    return pd.DataFrame(lignes)


def apport_modele(resultat, verite, q, moitie="evaluation"):
    """Ce que le modele ajoute aux regles : anomalies trouvees SEULEMENT grâce à lui,
    et fausses alertes qu'il ajoute."""
    df = resultat[resultat["moitie"] == moitie]
    vrai = df["id_ecriture"].map(verite.set_index("id_ecriture")["anomalie"]).notna()
    regles = df["nb_regles"] > 0
    ajoutees = model.signal_modele(df, q) & ~regles
    return {"anomalies_ajoutees_par_le_modele": int((ajoutees & vrai).sum()),
            "fausses_alertes_ajoutees_par_le_modele": int((ajoutees & ~vrai).sum())}


def analyse_erreurs(resultat, verite, q, moitie="evaluation", top=10):
    """Faux positifs (ecritures normales signalees) et anomalies manquees, avec la cause du signal."""
    df = resultat[resultat["moitie"] == moitie].copy()
    df["type_verite"] = df["id_ecriture"].map(verite.set_index("id_ecriture")["anomalie"])
    signale = model.signal_combine(df, q)
    noms_regles = [c[len("regle_"):] for c in df.columns if c.startswith("regle_")]

    def source(ligne):
        s = [n for n in noms_regles if ligne[f"regle_{n}"]]
        if ligne["pct_modele"] >= 1 - q:
            s.append("modele")
        return " + ".join(s)

    fp = df[signale & df["type_verite"].isna()].copy()
    fp["source"] = fp.apply(source, axis=1) if len(fp) else ""
    manquees = df[~signale & df["type_verite"].notna()].copy()

    cols = ["id_ecriture", "type_ecriture", "compte_principal", "montant_mad", "z_montant",
            "nb_regles", "pct_modele", "raisons"]
    return {
        "fp_par_source": fp["source"].value_counts().head(top),
        "fp_par_type_ecriture": fp["type_ecriture"].value_counts().head(top),
        "fp_exemples": fp.sort_values("score_risque", ascending=False)[cols + ["source"]].head(top),
        "manquees_par_type": manquees["type_verite"].value_counts(),
        "manquees_exemples": manquees.sort_values("pct_modele", ascending=False)[cols + ["type_verite"]].head(top),
    }