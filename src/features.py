import logging
import sqlite3

import pandas as pd

from . import config

logger = logging.getLogger(__name__)

def lire_lignes():
    """Lire la table lignes"""
    if not config.FICHIER_DB.exists():
        raise FileNotFoundError("Base de donnees introuvable!")
    
    connexion = sqlite3.connect(config.FICHIER_DB)

    try:
        return pd.read_sql_query("SELECT * FROM lignes", connexion)
    finally:
        connexion.close()

def _type_ecriture(l):
    """Deduit le type d'ecriture d'apres les comptes touches"""
    d = pd.DataFrame({
        "id_ecriture": l["id_ecriture"],
        "paie": l["compte"] == "6171",
        "virement_salaires": (l["compte"] == "4432") & (l["debit"] > 0),
        "loyer": l["compte"] == "6131",
        "frais_bancaires": l["compte"] == "6147",
        "caisse": l["compte"] == "5161",
        "facture_fournisseur": (l["compte"] == "4411") & (l["credit"] > 0),
        "reglement_fournisseur": (l["compte"] == "4411") & (l["debit"] > 0),
        "facture_client": (l["compte"] == "3421") & (l["debit"] > 0),
        "encaissement_client": (l["compte"] == "3421") & (l["credit"] > 0),
    })

    flags = d.groupby("id_ecriture").any()
    type_ecriture = pd.Series("autre",index=flags.index)

    for nom in reversed(list(flags.columns)):
        type_ecriture = type_ecriture.where(~flags[nom], nom)
    return type_ecriture

def construire_ecritures(lignes):
    """Agrege les lignes en une ligne par ecriture"""
    l = lignes.copy()

    ecritures = l.groupby("id_ecriture").agg(
        date_comptable=("date_comptable", "first"),
        devise=("devise", "first"),
        tiers=("tiers", "first"),
        saisi_par=("saisi_par", "first"),
        approuve_par=("approuve_par", "first"),
        centre_de_cout=("centre_de_cout", "first"),
        description=("description", "first"),
        nb_lignes=("id_ligne", "count"),
        montant_mad=("montant_ecriture_mad", "first"),
        montant_devise=("debit", "sum"),
        ecart_ecriture=("ecart_ecriture", "first"),
        desequilibree=("desequilibree", "max"),
    )

    ecritures["type_ecriture"] = _type_ecriture(l)

    # principal = compte de cahrge, produit ou d'immobilisation
    condidats = l[l["compte"].str[0].isin(["2","6","7"])]
    principal = (condidats.sort_values("montant_ligne_mad", ascending=False)
                 .drop_duplicates("id_ecriture")
                 .set_index("id_ecriture")["compte"])
    ecritures["compte_principal"] = principal

    # calendrier
    dates = pd.to_datetime(ecritures["date_comptable"])
    ecritures["jour_semaine"] = dates.dt.day_of_week
    ecritures["est_ferie"] = dates.dt.date.isin(set(config.JOURS_FERIES))

    return ecritures.reset_index()

def charger_ecritures():
    ecritures = construire_ecritures(lire_lignes())
    logger.info("Ecritures chargees: %d", len(ecritures))
    return ecritures