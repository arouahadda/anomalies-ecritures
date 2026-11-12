"Compare l'ingestion au verite terrain"
import sqlite3
import pandas as pd
from . import config

def main():
    con = sqlite3.connect(config.FICHIER_DB)
    rejets = pd.read_sql("SELECT * FROM rejets", con)
    desq = pd.read_sql("SELECT DISTINCT id_ecriture FROM lignes WHERE desequilibree = 1", con)
    con.close()

    qualite = pd.read_csv(config.FICHIER_VERITE_QUALITE, dtype=str)
    verite = pd.read_csv(config.FICHIER_VERITE, dtype=str)

    injectees = set(qualite["id_ecriture"])
    rejetees = set(rejets["id_ecriture"])
    print("Erreurs de qualité : écritures injectées =", len(injectees), "| rejetées =", len(rejetees))
    print("Ensembles identiques :", injectees == rejetees)
    print("Injectées non rejetées :", len(injectees - rejetees))
    print("Rejetées non injectées :", len(rejetees - injectees))

    correspondance = {
        "date_mal_formatee": "date_invalide",
        "champ_vide" : "champ_obligatoire_vide",
        "devise_inconnue": "devise_inconnue"
    }

    print("\nMotifs :")
    for type_err, motif in correspondance.items():
        ids_verite = set(qualite.loc[qualite["type_erreur"] == type_err, "id_ecriture"])
        ids_motifs = set(rejets.loc[rejets["motif_rejet"].str.contains(motif, regex=False), "id_ecriture"])
        print(f"    {type_err} <-> {motif} : {ids_verite == ids_motifs}")

    ids_desq_verite = set(verite.loc[verite["anomalie"] == "desequilibre", "id_ecriture"])
    print("\nDesequilibre signales = desequilibres injectes :",
          set(desq["id_ecriture"]) == ids_desq_verite)
    print("Anomalies injectees rejetees par erreur :",
          len(set(verite["id_ecriture"]) & rejetees), "(doit etre 0)")



if __name__ == "__main__":
    main()