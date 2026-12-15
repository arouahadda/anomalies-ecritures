from datetime import date, timedelta
import copy
from collections import Counter

import pandas as pd
import numpy as np
from faker import Faker
from . import config
from .reference_data import PLAN_COMPTABLE

USERS = [f"U{n:02d}" for n in range(1, 11)]
APPROBATEURS = ["A01", "A02", "A03"]
FAKER = Faker("fr_FR")
FAKER.seed_instance(config.SEED)
COMPTES_ACHAT = {
    "6111": {
        "mediane": 4500,
        "sigma": 0.8,
        "centre_cout": "COMMERCIAL",
    },
    "6121": {
        "mediane": 2500,
        "sigma": 0.4,
        "centre_cout": "ADMINISTRATION",
    },
    "6122": {
        "mediane": 1800,
        "sigma": 0.6,
        "centre_cout": "PRODUCTION",
    },
    "6125": {
        "mediane": 600,
        "sigma": 0.5,
        "centre_cout": "LOGISTIQUE",
    }
}
COMPTES_VENTE = {
    "7111": {
        "mediane": 8000,
        "sigma": 0.45,
        "centre_cout": "COMMERCIAL",
    },
    "7124": {
        "mediane": 5000,
        "sigma": 0.5,
        "centre_cout": "COMMERCIAL",
    }
}


rng = np.random.default_rng(config.SEED)

def ecrire_plan_comptable_csv(fichier_plan):
    """Écrit le plan comptable dans un fichier CSV."""
    fichier_plan.parent.mkdir(parents=True, exist_ok=True)

    df_plan = pd.DataFrame(PLAN_COMPTABLE, columns=["compte", "libelle_compte", "classe"])
    df_plan.to_csv(fichier_plan, index=False, sep=",", encoding="utf-8")

# FICHIER_PLAN = config.DATA_REF / "plan_comptable.csv" Pour l'appel

def creer_calendrier():
    """Crée un calendrier de travail pour l'année de l'exercice, en excluant les week-ends et les jours fériés."""
    start_date = date(config.EXERCICE, 1, 1)
    end_date = date(config.EXERCICE, 12, 31)
    all_dates = pd.date_range(start=start_date, end=end_date, freq='D')

    
    # Exclure les week-ends
    workdays = all_dates[~all_dates.day_of_week.isin([5, 6])]
    
    # Exclure les jours fériés
    holidays_set = set(config.JOURS_FERIES)
    workdays = [d.date() for d in workdays if d.date() not in holidays_set]

    weekend_set = all_dates[all_dates.day_of_week.isin([5, 6])]
    jours_non_ouvres = holidays_set.union(set(weekend_set.date))
    jours_non_ouvres = sorted(jours_non_ouvres)
    
    return workdays, jours_non_ouvres

def creer_tiers(n, n_eur, n_usd, comptes=None):
    """Crée des tiers (clients et fournisseurs) avec des devises différentes."""
    n_mad = n - n_eur - n_usd
    noms = []
    for _ in range(n):
        name = FAKER.company()
        while name in noms:
            name = FAKER.company()
        noms.append(name)

    devises = ["EUR"] * n_eur + ["USD"] * n_usd + ["MAD"] * n_mad
    rng.shuffle(devises)

    tiers = []

    for nom,devise in zip(noms, devises):
        t = {"nom": nom, "devise": devise}
        if comptes is not None:
            t["compte"] = str(rng.choice(comptes))
        tiers.append(t)

    return tiers

def tirer_montant_ht(compte, devise):
    """Tire un montant HT basé sur le compte et la devise."""

    if compte in COMPTES_ACHAT:
        mediane = COMPTES_ACHAT[compte]["mediane"]
        sigma = COMPTES_ACHAT[compte]["sigma"]
    elif compte in COMPTES_VENTE:
        mediane = COMPTES_VENTE[compte]["mediane"]
        sigma = COMPTES_VENTE[compte]["sigma"]
    else:
        raise ValueError(f"Compte inconnu: {compte}")

    montant_mad = rng.lognormal(mean=np.log(mediane), sigma=sigma)

    # Ajuster le montant selon la devise
    return round(montant_mad / config.TAUX_GENERATION[devise], 2)

def creer_ecriture_achat(date_ecriture, ht, compte, fournisseur):
    """Crée une écriture d'achat avec les informations fournies."""
    if fournisseur["devise"] == "MAD":
        tva = round(ht * config.TVA, 2)
        total = round(ht + tva, 2)
        lignes = [
            {"compte":compte, "debit": ht, "credit": 0},
            {"compte":"3455", "debit": tva, "credit": 0},
            {"compte":"4411", "debit": 0, "credit": total}
        ]
        ttc = total
    else:
        lignes = [
            {"compte":compte, "debit": ht, "credit": 0},
            {"compte":"4411", "debit": 0, "credit": ht}
        ]
        ttc = ht

    return {
        "kind": "achat",
        "date": date_ecriture,
        "devise": fournisseur["devise"],
        "tiers": fournisseur["nom"],
        "description": f"Achat de biens/services auprès de {fournisseur['nom']}",
        "centre_de_cout": COMPTES_ACHAT[compte]["centre_cout"],
        "saisisseur": str(rng.choice(USERS)),
        "approbateur": str(rng.choice(APPROBATEURS)),
        "ttc": ttc,
        "lignes": lignes
    }

def prochain_jour_ouvre(d):
    """Retourne la date donnée si elle est ouvrée, sinon le prochain jour ouvré."""
    fin = date(config.EXERCICE, 12, 31)
    while d <= fin:
        if d.weekday() < 5 and d not in config.JOURS_FERIES:
            return d
        d += timedelta(days=1)
    return None

def creer_ecriture_vente(date_ecriture, ht, compte, client):
    """Crée une écriture de vente avec les informations fournies."""
    if client["devise"] == "MAD":
        tva = round(ht * config.TVA, 2)
        total = round(ht + tva, 2)
        lignes = [
            {"compte":compte, "debit": 0, "credit": ht},
            {"compte":"4455", "debit": 0, "credit": tva},
            {"compte":"3421", "debit": total, "credit": 0}
        ]
        ttc = total
    else:
        lignes = [
            {"compte":compte, "debit": 0, "credit": ht},
            {"compte":"3421", "debit": ht, "credit": 0}
        ]
        ttc = ht

    return {
        "kind": "vente",
        "date": date_ecriture,
        "devise": client["devise"],
        "tiers": client["nom"],
        "description": f"Vente de biens/services à {client['nom']}",
        "centre_de_cout": COMPTES_VENTE[compte]["centre_cout"],
        "saisisseur": str(rng.choice(USERS)),
        "approbateur": str(rng.choice(APPROBATEURS)),
        "ttc": ttc,
        "lignes": lignes
    }

def creer_loyer(date_ecriture):
    """Crée une écriture de loyer avec les informations fournies."""
    montant = 12000.00
    lignes = [
        {"compte":"6131", "debit": montant, "credit": 0},
        {"compte":"5141", "debit": 0, "credit": montant}
    ]

    return {
        "kind": "loyer",
        "date": date_ecriture,
        "devise": "MAD",
        "tiers": "Bailleur",
        "description": "Paiement du loyer mensuel",
        "centre_de_cout":"ADMINISTRATION",
        "saisisseur": str(rng.choice(USERS)),
        "approbateur": str(rng.choice(APPROBATEURS)),
        "ttc": montant,
        "lignes": lignes
    }

def creer_frais_bancaire(date_frais, montant):
    """Crée une écriture de frais bancaires avec les informations fournies."""
    montant = round(montant, 2)

    lignes = [
        {"compte":"6147", "debit": montant, "credit": 0},
        {"compte":"5141", "debit": 0, "credit": montant}
    ]

    return {
        "kind": "frais_bancaires",
        "date": date_frais,
        "devise": "MAD",
        "tiers": "Banque",
        "description": "Frais bancaires mensuels",
        "centre_de_cout":"FINANCE",
        "saisisseur": str(rng.choice(USERS)),
        "approbateur": str(rng.choice(APPROBATEURS)),
        "ttc": montant,
        "lignes": lignes
    }

def creer_salaire(date_paie,brut, net):
    """Crée une écriture de salaire avec les informations fournies."""
    charges_sociales = round(brut * 0.21, 2)
    cnss = round(brut + charges_sociales - net, 2)

    lignes = [
        {"compte":"6171", "debit": brut, "credit": 0},
        {"compte":"6174", "debit": charges_sociales, "credit": 0},
        {"compte":"4432", "debit": 0, "credit": net},
        {"compte":"4441", "debit": 0, "credit": cnss}
    ]

    return {
        "kind": "salaires",
        "date": date_paie,
        "devise": "MAD",
        "tiers": "Personnel",
        "description": "Comptabilisation de la paie mensuelle",
        "centre_de_cout":"ADMINISTRATION",
        "saisisseur": str(rng.choice(USERS)),
        "approbateur": str(rng.choice(APPROBATEURS)),
        "ttc": brut,
        "lignes": lignes
    }

def creer_virement_salaire(date_virement, net):
    """Crée une écriture de virement de salaire avec les informations fournies."""
    net = round(net, 2)
    
    lignes = [
        {"compte":"4432", "debit": net, "credit": 0},
        {"compte":"5141", "debit": 0, "credit": net}
    ]

    return {
        "kind": "virement_salaires",
        "date": date_virement,
        "devise": "MAD",
        "tiers": "Personnel",
        "description": "Virement des salaires nets",
        "centre_de_cout":"ADMINISTRATION",
        "saisisseur": str(rng.choice(USERS)),
        "approbateur": str(rng.choice(APPROBATEURS)),
        "ttc": net,
        "lignes": lignes
    }

def creer_depense(date_depense, montant):
    """Crée une écriture de caisse avec les informations fournies."""
    montant = round(montant, 2)

    lignes = [
        {"compte":"6125", "debit": montant, "credit": 0},
        {"compte":"5161", "debit": 0, "credit": montant}
    ]

    return {
        "kind": "caisse",
        "date": date_depense,
        "devise": "MAD",
        "tiers": "Divers",
        "description": "Petite dépense réglée en espèces",
        "centre_de_cout":"LOGISTIQUE",
        "saisisseur": str(rng.choice(USERS)),
        "approbateur": str(rng.choice(APPROBATEURS)),
        "ttc": montant,
        "lignes": lignes
    }

def creer_reglement(date_reglement, montant, tiers, devise, sens):
    if sens == "fournisseur":
        kind = "paiement"
        lignes = [
            {"compte":"4411", "debit": montant, "credit": 0},
            {"compte":"5141", "debit": 0, "credit": montant}
        ]
    else:
        kind = "encaissement"
        lignes = [
            {"compte":"3421", "debit": 0, "credit": montant},
            {"compte":"5141", "debit": montant, "credit": 0}
        ]
    return {
        "kind": kind,
        "date": date_reglement,
        "devise": devise,
        "tiers": tiers,
        "description": f"Règlement {sens} {tiers}",
        "centre_de_cout": "FINANCE",
        "saisisseur": str(rng.choice(USERS)),
        "approbateur": str(rng.choice(APPROBATEURS)),
        "ttc": montant,
        "lignes": lignes
    }

def est_equilibree(e):
    return abs(sum(l["debit"] for l in e["lignes"]) - sum(l["credit"] for l in e["lignes"])) <= 0.005

def generer_ecritures_normales(fournisseurs, clients, ouvres):
    ecriture = []
    for _ in range(config.N_ACHATS):
        f = fournisseurs[int(rng.integers(len(fournisseurs)))]
        d = ouvres[int(rng.integers(len(ouvres)))]
        ht = tirer_montant_ht(f["compte"], f["devise"])
        ecriture.append(creer_ecriture_achat(d, ht, f["compte"], f))

    for _ in range(config.N_VENTES):
        c = clients[int(rng.integers(len(clients)))]
        d = ouvres[int(rng.integers(len(ouvres)))]
        ht = tirer_montant_ht(c["compte"], c["devise"])
        ecriture.append(creer_ecriture_vente(d, ht, c["compte"], c))

    achats = [e for e in ecriture if e["kind"] == "achat"]
    ventes = [e for e in ecriture if e["kind"] == "vente"]
    for e in achats :
        if rng.random() < 0.85:
            d_reg = prochain_jour_ouvre(e["date"] + timedelta(days=int(rng.integers(15, 61))))
            if d_reg:
                ecriture.append(creer_reglement(d_reg, e["ttc"], e["tiers"], e["devise"], "fournisseur"))

    for e in ventes:
        if rng.random() < 0.85:
            d_reg = prochain_jour_ouvre(e["date"] + timedelta(days=int(rng.integers(15, 61))))
            if d_reg:
                ecriture.append(creer_reglement(d_reg, e["ttc"], e["tiers"], e["devise"], "client"))

    for mois in range(1, 13):
        date_loyer = prochain_jour_ouvre(date(config.EXERCICE, mois, 1))

        if date_loyer:
            ecriture.append(creer_loyer(date_loyer))

    for mois in range(1, 13):
        date_frais = prochain_jour_ouvre(date(config.EXERCICE, mois, 5))

        if date_frais:
            montant_frais = round(rng.uniform(60, 450), 2)
            ecriture.append(creer_frais_bancaire(date_frais, montant_frais))

    for mois in range(1, 13):
        jours_du_mois =[
            j for j in ouvres
            if j.month == mois
        ]
        if jours_du_mois:
            date_paie = max(jours_du_mois)  

            brut = round(rng.uniform(150000, 300000), 2)
            net = round(brut * 0.8, 2)
            ecriture.append(creer_salaire(date_paie, brut, net))
            ecriture.append(creer_virement_salaire(date_paie, net))  

    for _ in range(config.N_CAISSE):
        date_depense = ouvres[int(rng.integers(len(ouvres)))]
        montant = round(rng.uniform(80, 1500), 2)
        ecriture.append(creer_depense(date_depense, montant))    

    return ecriture

def assembler(ecritures):

    libelles_comptes = {
        str(compte): libelle
        for compte, libelle, classe in PLAN_COMPTABLE
    }

    ecritures_triees = [
        (e, rng.random()) for e in ecritures
    ]

    ecritures_triees.sort(
        key=lambda element: (element[0]["date"], element[1])
    )

    for i, (e, _) in enumerate(ecritures_triees, start=1):
        e["id"] = f"E-{i:06d}"

    journal = []

    for e, _ in ecritures_triees:
        for id_ligne, ligne in enumerate(e["lignes"], start=1):
            journal.append({
                "id_ecriture": e["id"],
                "id_ligne": f"L-{id_ligne:02d}",
                "date_comptable": e["date"].isoformat(),
                "compte": ligne["compte"],
                "libelle_compte": libelles_comptes.get(ligne["compte"], ""),
                "debit": ligne["debit"],
                "credit": ligne["credit"],
                "devise": e["devise"],
                "saisi_par": e["saisisseur"],
                "approuve_par": e["approbateur"],
                "tiers": e["tiers"],
                "description": e["description"],
                "centre_de_cout": e["centre_de_cout"]
            })
    
    colonnes = [
        "id_ecriture",
        "id_ligne",
        "date_comptable",
        "compte",
        "libelle_compte",
        "debit",
        "credit",
        "devise",
        "saisi_par",
        "approuve_par",
        "tiers",
        "description",
        "centre_de_cout"
    ]

    df_journal = pd.DataFrame(journal, columns=colonnes)

    verite = []

    for e, _ in ecritures_triees:
        anomalie = e.get("anomalie")

        if anomalie:
            detail = None
            if anomalie == "doublon":
                detail = f"Copie de {e['origine']['id']}"
            verite.append({
                "id_ecriture": e["id"],
                "anomalie": anomalie,
                "detail": detail
            })

    df_verite = pd.DataFrame(
        verite,
        columns=["id_ecriture", "anomalie", "detail"]
        )

    return df_journal, df_verite

def injecter_anomalies(ecritures, fournisseurs, ouvres, non_ouvres):
    """Injecte des anomalies dans les écritures comptables."""
    repartition = config.REPARTITION_ANOMALIES

    if not np.isclose(sum(repartition.values()), 1.0):
        raise ValueError("La somme des valeurs de REPARTITION_ANOMALIES doit être égale à 1.0")

    types_supportes = {"desequilibre", "separation_taches", "doublon", "montant_rond", "weekend_ferie", "seuil_approbation", "montant_extreme"}
    types_configures = set(repartition)

    if types_configures != types_supportes:
        raise ValueError("Les types d'anomalies configurés ne correspondent pas à ceux supportés")

    n_anom = round(len(ecritures) * config.TAUX_ANOMALIES)

    nombres = {
        anomalie : round(n_anom * part)
        for anomalie, part in repartition.items()
    }

    difference = n_anom - sum(nombres.values())
    dernier_type = list(nombres)[-1]
    nombres[dernier_type] += difference

    utilises = set()

    compteur = Counter(e["kind"] for e in ecritures)

    print("Nombre d'écritures par type :")
    for kind, nombre in compteur.items():
        print(kind, ":", nombre)

    print("\nAnomalies demandées :")
    print(nombres)

    def piocher(types_eligibles, k):
        """Selectionne k ecritures eligibles qui n'ont pas encore ete utilisees."""

        indices = [
            i for i, e in enumerate(ecritures)
            if e["kind"] in types_eligibles and i not in utilises
        ]

        if len(indices) < k:
            raise ValueError(f"Pas assez d'écritures disponibles pour injecter {k} anomalies de types {types_eligibles}")

        selection = rng.choice(indices, size=k, replace=False)
        for i in selection:
            utilises.add(i)

        return [int(i) for i in selection]

    nouvelles = []
    fourn_mad =[f for f in fournisseurs if f["devise"] == "MAD"]
    seuil = config.SEUIL_APPROBATION

    # type 1 : déséquilibre

    indices = piocher (
        {"achat","vente","caisse"},
        nombres["desequilibre"]
    )

    for i in indices:
        e = ecritures[i]

        ligne = e["lignes"][int(rng.integers(len(e["lignes"])))]

        colonne = "debit" if ligne["debit"]!= 0 else "credit"

        montant_initial = ligne[colonne]

        if rng.random() < 0.5:
            ecart = round(float(rng.uniform(0.01, 2.00)), 2)
        else:
            ecart = round(float(rng.uniform(10.00, 800.00)), 2)

        # Ajouter ou retrancher l'ecart si diff negative on augmente 
        if rng.random() < 0.5 and montant_initial - ecart > 0:
            nouveau_montant = montant_initial - ecart
        else:
            nouveau_montant = montant_initial + ecart

        ligne[colonne] = round(nouveau_montant, 2)
        e["anomalie"] = "desequilibre"

    # type 2 : séparation des tâches
    indices = piocher(
        {"achat","vente", "paiement"},
        nombres["separation_taches"]
    )

    variantes = [
        "meme_personne",
        "approbateur_saisit",
        "approbateur_absent"
    ]

    for i in indices:
        e = ecritures[i]
        variante = rng.choice(
            variantes,
            p = [0.5, 0.3, 0.2]
        )    

        if variante == "meme_personne":
            e["approbateur"] = e["saisisseur"]
        elif variante == "approbateur_saisit":
            e["saisisseur"] = "A01"
            e["approbateur"] = "A01"
        elif variante == "approbateur_absent":
            e["approbateur"] = None

        e["anomalie"] = "separation_taches"

    # type 3 : doublon (copie d'un achat, meme tiers/montant, date identique ou proche)
    for i in piocher({"achat"}, nombres["doublon"]):
        orig = ecritures[i]
        copie = copy.deepcopy(orig)
        decalage = int(rng.choice([0, 0, 1, 2, 3, 5]))
        copie["date"] = prochain_jour_ouvre(orig["date"] + timedelta(days=decalage)) or orig["date"]
        if rng.random() < 0.4:
            copie["saisisseur"] = str(rng.choice(USERS))
        copie["anomalie"] = "doublon"
        copie["origine"] = orig
        nouvelles.append(copie)

    # type 4 : montant rond , concentres sur 5 fournisseurs
    favoris = [fourn_mad[int(k)] for k in rng.choice(len(fourn_mad), size=5, replace=False)]
    for _ in range(nombres["montant_rond"]):
        f = favoris[int(rng.integers(len(favoris)))]
        ht = float(rng.choice([5000, 10000, 15000, 20000, 25000, 50000, 100000],
                              p=[0.25, 0.25, 0.15, 0.15, 0.08, 0.08, 0.04]))
        e = creer_ecriture_achat(ouvres[int(rng.integers(len(ouvres)))], ht, f["compte"], f)
        e["anomalie"] = "montant_rond"
        nouvelles.append(e)

    # type 5 : weekend ou jour férié
    for _ in range(nombres["weekend_ferie"]):
        d = non_ouvres[int(rng.integers(len(non_ouvres)))]
        if rng.random() < 0.65:
            f = fourn_mad[int(rng.integers(len(fourn_mad)))]
            e = creer_ecriture_achat(d, tirer_montant_ht(f["compte"], "MAD"), f["compte"], f)
        else:
            e = creer_depense(d, round(float(rng.uniform(80, 1500)), 2))
        e["anomalie"] = "weekend_ferie"
        nouvelles.append(e)

    # type 6 : juste sous le seuil + factures fractionnées
    restant = nombres["seuil_approbation"]
    while restant > 0:
        f = fourn_mad[int(rng.integers(len(fourn_mad)))]
        if restant < 2 or rng.random() < 0.55:
            montants = [float(rng.uniform(0.90 * seuil, seuil - 10))]
        else:
            k = min(int(rng.integers(2, 5)), restant)
            bas = 0.52 * seuil if k == 2 else 0.35 * seuil
            montants = [float(rng.uniform(bas, 0.98 * seuil)) for _ in range(k)]
        base = ouvres[int(rng.integers(len(ouvres)))]
        for m in montants:
            d = prochain_jour_ouvre(base + timedelta(days=int(rng.integers(0, 6)))) or base
            e = creer_ecriture_achat(d, round(m / (1 + config.TVA), 2), f["compte"], f)
            e["anomalie"] = "seuil_approbation"
            nouvelles.append(e)
        restant -= len(montants)

    # type 7 : montants extrêmes (12 à 45 fois la médiane du compte)
    for _ in range(nombres["montant_extreme"]):
        c = str(rng.choice(list(COMPTES_ACHAT)))
        f = fourn_mad[int(rng.integers(len(fourn_mad)))]
        ht = round(COMPTES_ACHAT[c]["mediane"] * float(rng.uniform(12, 45)), 2)
        e = creer_ecriture_achat(ouvres[int(rng.integers(len(ouvres)))], ht, c, f)
        e["anomalie"] = "montant_extreme"
        nouvelles.append(e)

    ecritures.extend(nouvelles)

    return ecritures

def injecter_erreurs_qualite(df, ids_anomalies):
    n = round(len(df) * config.TAUX_ERREURS_QUALITE)
    candidats = df.index[~df["id_ecriture"].isin(ids_anomalies)]
    choix = rng.choice(candidats, size=n, replace=False)
    journal = []
    for idx in choix:
        type_err = str(rng.choice(["date_mal_formatee", "champ_vide", "devise_inconnue"],
                                  p=[0.4, 0.35, 0.25]))
        if type_err == "date_mal_formatee":
            d = pd.Timestamp(df.at[idx, "date_comptable"])
            df.at[idx, "date_comptable"] = [d.strftime("%d/%m/%Y"),
                                            f"{d.year}-13-{d.day:02d}", "n/a"][int(rng.integers(3))]
            champ = "date_comptable"
        elif type_err == "champ_vide":
            champ = str(rng.choice(["compte", "date_comptable", "saisi_par"]))
            df.at[idx, champ] = ""
            if champ == "compte":
                df.at[idx, "libelle_compte"] = ""
        else:
            df.at[idx, "devise"] = str(rng.choice(["GBP", "XXX", "DZD", "CHF"]))
            champ = "devise"
        journal.append({"id_ecriture": df.at[idx, "id_ecriture"],
                        "id_ligne": df.at[idx, "id_ligne"],
                        "type_erreur": type_err, "champ": champ})
    return df, pd.DataFrame(journal)




if __name__ == "__main__":
    # Écrire le plan comptable dans un fichier CSV
    ecrire_plan_comptable_csv(config.FICHIER_PLAN)
    
    # Créer le calendrier de travail et afficher les résultats
    ouvres, non_ouvres = creer_calendrier()

    # Creer des fournisseurs et des clients avec des devises différentes
    fournisseurs = creer_tiers(45, 10, 5, comptes=list(COMPTES_ACHAT))

    clients = creer_tiers(60, 10, 5, comptes=list(COMPTES_VENTE))

    # Générer les écritures normales
    ecritures = generer_ecritures_normales(fournisseurs, clients, ouvres)

    desequilibrees = [e for e in ecritures if not est_equilibree(e)]

    nombre_desiquilbrees_attendues = round(
        round(len(ecritures) * config.TAUX_ANOMALIES) * config.REPARTITION_ANOMALIES["desequilibre"]
    )

    print("Nombre total d'écritures :", len(ecritures))
    print("Nombre d'écritures déséquilibrées :", len(desequilibrees))
    print("Nombre d'écritures déséquilibrées attendues :", nombre_desiquilbrees_attendues)

    print(
        "Nombre total de lignes :",
        sum(len(e["lignes"]) for e in ecritures)
    )

    ecritures = injecter_anomalies(ecritures, fournisseurs, ouvres, non_ouvres)
    df_journal, df_verite = assembler(ecritures)

    nombre_lignes = len(df_journal)
    nombre_ecritures = df_journal["id_ecriture"].nunique()
    taux_reel = len(df_verite) / nombre_ecritures

    print("\n--- Totaux après injection ---")
    print("Nombre total de lignes :", nombre_lignes)
    print("Nombre total d'écritures :", nombre_ecritures)
    print("Nombre total d'anomalies :", len(df_verite))
    print(f"Taux réel d'anomalies : {taux_reel:.2%}")
    
    df_journal, df_qualite = injecter_erreurs_qualite(df_journal, set(df_verite["id_ecriture"]))

    config.FICHIER_JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    config.FICHIER_VERITE.parent.mkdir(parents=True, exist_ok=True)

    df_journal.to_csv(config.FICHIER_JOURNAL, index=False, sep=",", encoding="utf-8", float_format="%.2f")
    df_verite.to_csv(config.FICHIER_VERITE, index=False, sep=",", encoding="utf-8", float_format="%.2f")
    df_qualite.to_csv(config.FICHIER_VERITE_QUALITE, index=False, sep=",", encoding="utf-8", float_format="%.2f")

    print("Journal enregistre :", config.FICHIER_JOURNAL)
    print("Vérité terrain enregistre :", config.FICHIER_VERITE)
    print("Qualité enregistre :", config.FICHIER_VERITE_QUALITE)

    df = pd.read_csv(config.FICHIER_JOURNAL)
    vt = pd.read_csv(config.FICHIER_VERITE)

    print("\nNombre d'anomalies par type :")
    print(vt["anomalie"].value_counts())
    
    dq = pd.read_csv(config.FICHIER_VERITE_QUALITE)

    print("\nNombre d'erreurs de qualité par type :")
    print(dq["type_erreur"].value_counts())

    print("Nombre total d'erreurs de qualité :", len(dq))


    totaux = df.groupby("id_ecriture")[["debit", "credit"]].sum()

    ids_journal = set(
        totaux.index[
            (totaux["debit"] - totaux["credit"]).abs() > 0.005
        ]
    )

    # IDs des écritures déclarées déséquilibrées dans la vérité terrain
    ids_verite = set(
        vt.loc[
            vt["anomalie"] == "desequilibre",
            "id_ecriture"
        ]
    )

    print("IDs identiques :", ids_journal == ids_verite)
    print("Déséquilibres détectés :", len(ids_journal))
    print("Déséquilibres attendus :", len(ids_verite))



    ids_weekend = set(
        vt.loc[
            vt["anomalie"] == "weekend_ferie",
            "id_ecriture"
        ]
    )

    df["date_comptable"] = pd.to_datetime(
        df["date_comptable"],
        errors="coerce"
    )

    df_non_weekend = df[
        ~df["id_ecriture"].isin(ids_weekend)
    ]

    dates_non_ouvrables = df_non_weekend[
        (df_non_weekend["date_comptable"].dt.day_of_week >= 5)
        | (df_non_weekend["date_comptable"].dt.date.isin(non_ouvres))
    ]

    print(
        "Écritures non marquées weekend_ferie sur un jour non ouvré :",
        dates_non_ouvrables["id_ecriture"].nunique()
    )

    # Vérification de la séparation des tâches

    ids_separation = set(
        vt.loc[
            vt["anomalie"] == "separation_taches",
            "id_ecriture"
        ]
    )

    # Une seule ligne par écriture
    ecritures_uniques = df.drop_duplicates("id_ecriture").copy()

    # Exclure les écritures volontairement marquées comme anomalies
    df_non_separation = ecritures_uniques[
        ~ecritures_uniques["id_ecriture"].isin(ids_separation)
    ]

    # Vérifier les violations
    approbateur_vide = (
        df_non_separation["approuve_par"].isna()
        | (df_non_separation["approuve_par"].astype(str).str.strip() == "")
    )

    meme_personne = (
        df_non_separation["saisi_par"]
        == df_non_separation["approuve_par"]
    )

    violations = df_non_separation[
        approbateur_vide | meme_personne
    ]

    print(
        "Violations de séparation des tâches hors anomalies :",
        violations["id_ecriture"].nunique()
    )