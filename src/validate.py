import pandas as pd
from . import config

FORMAT_DATE = r"\d{4}-\d{2}-\d{2}"

def valider_lignes(df_journal, df_plan):
    """ Valider les lignes du journal comptable. Renvoie : lignes valides, lignes rejetees avec motif. """

    df = df_journal.copy()
    comptes_autorises = set(df_plan["compte"])

    # 1. Champs obligatoires vides
    vide = {c: df[c].str.strip() == "" for c in config.COLONNES_OBLIGATOIRES}
    champ_vide = pd.DataFrame(vide).any(axis=1)

    # 2. Date : format AAAA-MM-JJ et date existante
    date_txt = df["date_comptable"].str.strip()
    date_ok = date_txt.str.fullmatch(FORMAT_DATE) & (
        pd.to_datetime(date_txt, format="%Y-%m-%d", errors="coerce").notna()
    )
    date_invalide = ~vide["date_comptable"] & ~date_ok

    # 3. Devise et compte (un champ vide est signale une seule fois comme champ vide)
    devise_inconnue = ~vide["devise"] & ~df["devise"].isin(config.DEVISES_CONNUES)
    compte_inconnu = ~vide["compte"] & ~df["compte"].isin(comptes_autorises)

    # 4. Montants : numeriques, postifis, un seul des deux cotes renseigne
    debit = pd.to_numeric(df["debit"], errors="coerce")
    credit = pd.to_numeric(df["credit"], errors="coerce")
    numerique = debit.notna() & credit.notna()
    montant_invalide = ~vide["debit"] & ~vide["credit"] & (
        ~numerique
        | (debit < 0) | (credit < 0)
        | ((debit == 0) & (credit == 0))
        | ((debit > 0) & (credit > 0))
    )

    # 5. Cle composit (id_ecriture, id_ligne) unique
    cle_dupliquee = df.duplicated(subset=["id_ecriture", "id_ligne"], keep=False)

    regles = {
        "champ_obligatoire_vide": champ_vide,
        "date_invalide": date_invalide,
        "devise_inconnue": devise_inconnue,
        "compte_inconnu": compte_inconnu,
        "montant_invalide": montant_invalide,
        "cle_dupliquee": cle_dupliquee,
    }

    motifs = pd.Series("", index=df.index)
    for nom, masque in regles.items():
        motifs = motifs.where(~masque, motifs + nom + "; ")
    motifs = motifs.str.rstrip("; ")

    # 6. Rejet de l'ecriture entire
    ligne_invalide = motifs != ""
    ids_invalides = set(df.loc[ligne_invalide, "id_ecriture"])
    autre_ligne = ~ligne_invalide & df["id_ecriture"].isin(ids_invalides)
    motifs = motifs.where(~autre_ligne, "autre_ligne_invalide")
    rejete = ligne_invalide | autre_ligne

    df_valides = df[~rejete].reset_index(drop=True)
    df_rejets = df[rejete].assign(motif_rejet=motifs[rejete]).reset_index(drop=True)
    return df_valides, df_rejets


def signaler_desequilibres(df_valides):
    df = df_valides.copy()

    df["debit"] = pd.to_numeric(df["debit"])
    df["credit"] = pd.to_numeric(df["credit"])
    g = df.groupby("id_ecriture")
    df["ecart_ecriture"] = (g["debit"].transform("sum") - g["credit"].transform("sum")).round(2)
    df["desequilibree"] = (df["ecart_ecriture"].abs() > config.TOLERANCE_EQUILIBRE).astype(int)

    return df