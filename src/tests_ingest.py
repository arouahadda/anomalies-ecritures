from src import ingest, fx

df_journal, df_plan = ingest.lire_sources()

df_taux = fx.obtenir_taux(
    "2025-01-02",
    "2025-01-10"
)

df_converti = fx.convertir_mad(
    df_journal.head(10),
    df_taux
)

print(
    df_converti[
        ["date_comptable", "devise", "debit",
         "credit", "montant_mad"]
    ]
)