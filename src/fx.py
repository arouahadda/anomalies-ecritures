import logging
import time
from datetime import timedelta
import requests
import pandas as pd
from . import config

logger = logging.getLogger(__name__)

URL_API = "https://api.frankfurter.dev/v2/rates"
MARGE_JOURS = 7     # jours demandes avant le début de l'exercice (pour reporter un taux au 1er janvier)
NB_ESSAIS = 3

def recuperer_taux_api(date_debut, date_fin):
    """Interroge l'API (avec nouvelles tentatives) et renvoie la reponse brute"""

    params = {
        "base": "EUR",
        "quotes": "MAD,USD",
        "from": date_debut,
        "to": date_fin
    }

    derniere_erreur = None

    for essai in range(1, NB_ESSAIS + 1):
        try:
            reponse = requests.get(URL_API, params=params, timeout=15)
            if not reponse.ok:
                logger.warning("API : réponse %s : %s", reponse.status_code, reponse.text[:300])
            reponse.raise_for_status()
            donnees = reponse.json()
            if not donnees:
                raise ValueError("Reponse vide de l'API")
            return pd.DataFrame(donnees)
        except (requests.RequestException, ValueError) as erreur:
            derniere_erreur = erreur
            logging.warning("API : essai %d/%d échoué (%s)", essai, NB_ESSAIS, erreur)
            if essai < NB_ESSAIS:
                time.sleep(2 * essai)
    raise derniere_erreur

def preparer_taux(df_brut):
    """Transformer les taux brut en taux exprimes en MAD"""
    colonnes_attendues = {"date", "quote", "rate"}

    if not colonnes_attendues <= set(df_brut.columns):
        raise ValueError(f"Format inattendu, colonnes recues: {list(df_brut.columns)}")

    df_large = df_brut.pivot(
        index = "date",
        columns = "quote",
        values = "rate"
    ).reset_index()
    if not {"MAD", "USD"} <= set(df_large.columns):
        raise ValueError("L'API n'a pas renvoye MAD et USD")

    df_final = pd.DataFrame()
    df_final["date"] = df_large["date"]
    df_final["MAD"] = 1.0
    df_final["EUR"] = df_large["MAD"]
    df_final["USD"] = df_large["MAD"] / df_large["USD"]

    df_final = df_final.melt(
        id_vars=["date"],
        var_name="devise",
        value_name="taux_mad"
    )

    return df_final

def completer_dates(df_taux, date_debut, date_fin):
    """Completer les jours sans cotation avec le dernier taux connu"""

    dates = pd.date_range(
        start=date_debut,
        end=date_fin,
        freq="D"
    )

    devises = ["MAD", "EUR", "USD"]

    index_complet = pd.MultiIndex.from_product(
        [dates, devises], # normalement doit etre unifier dans config ==> config.DEVISES_CONNUES
        names=["date", "devise"]
    )

    df_taux = df_taux.copy()
    df_taux["date"]=pd.to_datetime(df_taux["date"])

    df_complet = (
        df_taux.set_index(["date","devise"])
        .reindex(index_complet)
        .reset_index()
    )

    df_complet["taux_mad"] = (
        df_complet.groupby("devise")["taux_mad"].ffill()
    )

    manquants = int(df_complet["taux_mad"].isna().sum())
    if manquants:
        raise ValueError(f"{manquants} taux renstent manquants apres report du dernier taux connu")

    return df_complet

def sauvgarder_taux(df_taux):
    """"Sauvegarder les taux des API dans le fichier csv de secours."""

    fichier = config.FICHIER_TAUX_SECOURS
    # creer le dossier parent s'il n'existe pas
    fichier.parent.mkdir(parents=True, exist_ok=True)

    df_taux = df_taux.copy()
    df_taux["date"] = pd.to_datetime(
        df_taux["date"]
    ).dt.strftime("%Y-%m-%d")

    if fichier.exists():
        df_anciens = pd.read_csv(fichier)

        df_anciens["date"] = pd.to_datetime(
            df_anciens["date"]
        ).dt.strftime("%Y-%m-%d")

        df_taux = pd.concat(
            [df_anciens, df_taux],
            ignore_index=True
        )

    df_taux = df_taux.drop_duplicates(
        subset=["date","devise"],
        keep="last"
    )

    df_taux = df_taux.sort_values(
        by=["date","devise"]
    )

    df_taux.to_csv(fichier, index=False)

def lire_taux_secours(date_debut, date_fin):
    """Lit le fichier de secours sur la periode demandee."""
    fichier = config.FICHIER_TAUX_SECOURS
    if not fichier.exists():
        raise FileNotFoundError(f"API indisponible et fichier de secours absent: {fichier}")

    df = pd.read_csv(fichier, dtype={"date": str, "devise":str})
    df["date"] = pd.to_datetime(df["date"])
    df = df[(df["date"] >= date_debut) & (df["date"] <= date_fin)].copy()

    if df.empty or df["date"].min() > date_debut or df["date"].max() < date_fin:
        raise ValueError("Le fichier de secours ne couvre pas la periode demandee")
    return completer_dates(df, date_debut, date_fin)

def obtenir_taux(date_debut, date_fin):
    """Obtenir les taux depuis l'API ou le fichier secour"""
    date_debut = pd.to_datetime(date_debut)
    date_fin = pd.to_datetime(date_fin)
    debut_marge = date_debut - timedelta(days=MARGE_JOURS)
    try:
        logger.info("Tentative de recuperation depuis Frankfurter...")

        df_brut = recuperer_taux_api(debut_marge.strftime("%Y-%m-%d"), date_fin.strftime("%Y-%m-%d"))
        df_taux = preparer_taux(df_brut)
        logger.info("API : %d dates cotees recues", df_taux["date"].nunique())
        df_complet = completer_dates(df_taux,debut_marge,date_fin)
        sauvgarder_taux(df_complet)
        source = "API"

    except requests.RequestException as erreur:
        logger.warning("API inustilidable (%s) : bascule sur le fichier de secours", erreur)
        df_complet = lire_taux_secours(debut_marge, date_fin)
        source = "fichier de secours"

    df_complet = df_complet[df_complet["date"] >= date_debut].reset_index(drop=True)
    logger.info("Taux prets (source: %s, %d lignes)", source, len(df_complet))
    return df_complet

def convertir_mad(df_journal, df_taux):
    """Convertit les montants en MAD. a appeler apres la validation (date valides)."""
    df = df_journal.copy()
    df["date_comptable"] = pd.to_datetime(df["date_comptable"])
    df["debit"] = pd.to_numeric(df["debit"])
    df["credit"] = pd.to_numeric(df["credit"])

    taux = df_taux[["date", "devise", "taux_mad"]].copy()
    taux["date"] = pd.to_datetime(taux["date"])

    df = df.merge(
        df_taux,
        left_on=["date_comptable","devise"],
        right_on=["date","devise"],
        how="left", # conservant toutes les lignes du journal
        validate="many_to_one" # plusieurs lignes peuvent utiliser le meme taux, mais cpl date/devise doit etre unique
    )

    n_sans_taux = int(df["taux_mad"].isna().sum())
    if df["taux_mad"].isna().any():
        raise ValueError(f"{n_sans_taux} lignes sans taux de change")

    df["debit_mad"] = (df["debit"] * df["taux_mad"]).round(2)
    df["credit_mad"] = (df["credit"] * df["taux_mad"]).round(2)
    df["montant_ligne_mad"] = (df["debit_mad"] + df["credit_mad"]).round(2)
    df["solde_mad"] = (df["debit_mad"] - df["credit_mad"]).round(2)

    # montant de l'ecriture = le plus grand des totaux debit / credit
    totaux = df.groupby("id_ecriture")[["debit_mad", "credit_mad"]].transform("sum")
    df["montant_ecriture_mad"] = totaux.max(axis=1).round(2)

    df["date_comptable"] = df["date_comptable"].dt.strftime("%Y-%m-%d")
    df = df.drop(columns=["date"])

    return df

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")

    debut, fin = f"{config.EXERCICE}-01-01", f"{config.EXERCICE}-12-31"
    df_taux = obtenir_taux(debut, fin)

    print("\nLignes obtenues :", len(df_taux), "(attendu :", 365 * 3, ")")
    print("Valeurs manquantes :", int(df_taux["taux_mad"].isna().sum()))
    print("\nTaux au 1er janvier :")
    print(df_taux[df_taux["date"] == f"{config.EXERCICE}-01-01"])
    print("\nMin / max par devise :")
    print(df_taux.groupby("devise")["taux_mad"].agg(["min", "max"]))
    print(df_taux["date"].min())

    secours = pd.read_csv(config.FICHIER_TAUX_SECOURS)
    print("\nDoublons dans le fichier de secours :",
          int(secours.duplicated(subset=["date", "devise"]).sum()))