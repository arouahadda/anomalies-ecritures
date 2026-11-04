import collections
from datetime import date, timedelta
import copy

import pandas as pd
import numpy as np
from faker import Faker
import holidays
import config 
from reference_data import PLAN_COMPTABLE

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



if __name__ == "__main__":
    # Écrire le plan comptable dans un fichier CSV
    ecrire_plan_comptable_csv(config.FICHIER_PLAN)
    
    # Créer le calendrier de travail et afficher les résultats
    ouvres, non_ouvres = creer_calendrier()

    # Creer des fournisseurs et des clients avec des devises différentes
    fournisseurs = creer_tiers(45, 10, 5, comptes=list(COMPTES_ACHAT))

    print (len(fournisseurs))
    print ("Nom unique fournisseur:", len({t["nom"] for t in fournisseurs}))
    print(fournisseurs[0]["nom"],",", fournisseurs[0]["devise"])
    print(collections.Counter([t["devise"] for t in fournisseurs]))

    clients = creer_tiers(60, 10, 5, comptes=list(COMPTES_VENTE))

    print (len(clients))
    print ("Nom unique client:", len({t["nom"] for t in clients}))
    print(clients[0]["nom"],",", clients[0]["devise"])
    print(collections.Counter([t["devise"] for t in clients]))


    # 1. Générer les écritures
    
    #1.1 d'achat
    ecritures_achats = []
    for _ in range(config.N_ACHATS):
        f = fournisseurs[int(rng.integers(len(fournisseurs)))]
        d = ouvres[int(rng.integers(len(ouvres)))]
        ht = tirer_montant_ht(f["compte"], f["devise"])
        ecritures_achats.append(creer_ecriture_achat(d, ht, f["compte"], f))

    print("Exemple d'écriture d'achat:", ecritures_achats[0])

    #1.2 de ventes
    ecritures_ventes = []
    for _ in range(config.N_VENTES):
        c = clients[int(rng.integers(len(clients)))]
        d = ouvres[int(rng.integers(len(ouvres)))]
        ht = tirer_montant_ht(c["compte"], c["devise"])
        ecritures_ventes.append(creer_ecriture_vente(d, ht, c["compte"], c))

    print("Exemple d'écriture de vente:", ecritures_ventes[0])

    # 2. Vérifier l'équilibre des écritures ventes et achats
    
    desequilibrees_achats = [
        e for e in ecritures_achats
        if abs(sum(l["debit"] for l in e["lignes"]) - sum(l["credit"] for l in e["lignes"])) > 0.005
    ]
    print("Déséquilibrées:", len(desequilibrees_achats), "sur", len(ecritures_achats))
   
    desequilibrees_ventes = [
        e for e in ecritures_ventes
        if abs(sum(l["debit"] for l in e["lignes"]) - sum(l["credit"] for l in e["lignes"])) > 0.005
    ]
    print("Déséquilibrées ventes:", len(desequilibrees_ventes), "sur", len(ecritures_ventes))

    # 3. Générer des règlements pour les écritures et vérifier l'équilibre des règlements
    # 3.1 D'achats

    reglements_fournisseurs = []
    for e in ecritures_achats:
        if rng.random() < 0.85:
            d_reg = prochain_jour_ouvre(e["date"] + timedelta(days=int(rng.integers(15, 61))))
            if d_reg:
                reglements_fournisseurs.append(creer_reglement(d_reg, e["ttc"], e["tiers"], e["devise"], "fournisseur"))

    desequilibres_reglements_fournisseurs = [
        r for r in reglements_fournisseurs
        if abs(
            sum(l["debit"] for l in r["lignes"])
            - sum(l["credit"] for l in r["lignes"])
        ) > 0.005
    ]

    dates_invalides = [
        r for r in reglements_fournisseurs
        if r["date"].weekday() >= 5 or r["date"] in config.JOURS_FERIES
    ]

    print("Le nombre de règlements fournisseurs est:", len(reglements_fournisseurs))
    print("Règlements déséquilibrés fournisseurs:", len(desequilibres_reglements_fournisseurs),
                "sur", len(reglements_fournisseurs))
    print("Règlements sur des jours non ouvrés :", len(dates_invalides))

    # 3.2 De ventes
    reglements_clients = []
    for e in ecritures_ventes:
        if rng.random() < 0.85:
            d_reg = prochain_jour_ouvre(e["date"] + timedelta(days=int(rng.integers(15, 61))))
            if d_reg:
                reglements_clients.append(creer_reglement(d_reg, e["ttc"], e["tiers"], e["devise"], "client"))

    desequilibres_reglements_clients = [
        r for r in reglements_clients
        if abs(
            sum(l["debit"] for l in r["lignes"])
            - sum(l["credit"] for l in r["lignes"])
        ) > 0.005
    ]
    
    dates_invalides_clients = [
        r for r in reglements_clients
        if r["date"].weekday() >= 5 or r["date"] in config.JOURS_FERIES
    ]

    print("Le nombre de règlements clients est:", len(reglements_clients))
    print("Règlements déséquilibrés clients:", len(desequilibres_reglements_clients),
                "sur", len(reglements_clients))
    print("Règlements sur des jours non ouvrés :", len(dates_invalides_clients))

    # 4. Vérifier le nombre de factures dépassant le seuil d'approbation des achats

    factures_ttc_mad_fournisseurs = [
        e["ttc"] * config.TAUX_GENERATION[e["devise"]]
        for e in ecritures_achats   
    ]
    depassement_seuil_fournisseur = [
        montant for montant in factures_ttc_mad_fournisseurs
        if montant > 10000
    ]
    
    juste_sous_seuil_fournisseur =[
        montant for montant in factures_ttc_mad_fournisseurs
        if 9000 <= montant <= 9999
    ]
    
    total_factures_fournisseur = len(ecritures_achats)
    
    print("Factures dont TTC depassant 10 000:", 
            len(depassement_seuil_fournisseur),
            f"({len(depassement_seuil_fournisseur) / total_factures_fournisseur * 100:.2f} %)"
        )
    
    print("Factures dont TTC juste sous seuil:", 
            len(juste_sous_seuil_fournisseur),
            f"({len(juste_sous_seuil_fournisseur) / total_factures_fournisseur * 100:.2f} %)"
        )

    # 5. Generer le loyer annuel

    loyers = []

    for mois in range(1, 13):
        date_loyer = prochain_jour_ouvre(date(config.EXERCICE, mois, 1))

        if date_loyer:
            loyers.append(creer_loyer(date_loyer))

    desequilibres_loyers = [
        e for e in loyers
        if not est_equilibree(e)
    ]

    print("Nombre de loyers générés:", len(loyers))
    print("Nombre de loyers déséquilibrés:", len(desequilibres_loyers))

    # 6. Generer les frais bancaires mensuels

    frais_bancaires = []

    for mois in range(1, 13):
        date_frais = prochain_jour_ouvre(date(config.EXERCICE, mois, 5))

        if date_frais:
            montant_frais = round(rng.uniform(60, 450), 2)
            frais_bancaires.append(creer_frais_bancaire(date_frais, montant_frais))

    desequilibres_frais = [
        e for e in frais_bancaires
        if not est_equilibree(e)
        ]

    print("Nombre de frais bancaires générés:", len(frais_bancaires))
    print("Nombre de frais bancaires déséquilibrés:", len(desequilibres_frais))

    # 7. Generer les salaires mensuels

    ecritures_paies = []
    virements_salaires = []

    for mois in range(1, 13):
        jours_du_mois =[
            j for j in ouvres
            if j.month == mois
        ]
        if jours_du_mois:
            date_paie = max(jours_du_mois)  

            brut = round(rng.uniform(150000, 300000), 2)
            net = round(brut * 0.8, 2)
            ecritures_paies.append(creer_salaire(date_paie, brut, net))
            virements_salaires.append(creer_virement_salaire(date_paie, net))

    desequilibres_paies = [
        e for e in ecritures_paies
        if not est_equilibree(e)
    ]

    desequilibres_virements = [
        e for e in virements_salaires
        if not est_equilibree(e)
    ]

    print("Nombre de salaires générés:", len(ecritures_paies))
    print("Nombre de salaires déséquilibrés:", len(desequilibres_paies))
    print("Nombre de virements de salaire générés:", len(virements_salaires))
    print("Nombre de virements de salaire déséquilibrés:", len(desequilibres_virements))

    # 8. Generer les depenses en caisse mensuelles

    depenses_caisse = []
    for _ in range(config.N_CAISSE):
        date_depense = ouvres[int(rng.integers(len(ouvres)))]
        montant = round(rng.uniform(80, 1500), 2)
        depenses_caisse.append(creer_depense(date_depense, montant))

    desequilibres_depenses = [
        e for e in depenses_caisse
        if not est_equilibree(e)
    ]

    print("Nombre de dépenses en caisse générées:", len(depenses_caisse))
    print("Nombre de dépenses en caisse déséquilibrées:", len(desequilibres_depenses))