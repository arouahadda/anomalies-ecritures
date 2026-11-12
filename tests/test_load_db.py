import sqlite3
from src import config

connexion = sqlite3.connect(config.FICHIER_DB)

curseur = connexion.cursor()

tables = [
    "lignes",
    "rejets",
    "plan_comptable",
    "taux_change"
]

for table in tables:
    curseur.execute(f"SELECT COUNT(*) FROM {table}")
    nombre = curseur.fetchall()[0]

    print(f"{table}: {nombre} lignes")

connexion.close()