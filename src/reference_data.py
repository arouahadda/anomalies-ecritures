"""Plan comptable simplifié (inspiré du CGNC marocain) : (compte, libellé, classe).

Sélection de ~45 comptes réalistes. Les numéros sont à recouper avec le CGNC.
"""

PLAN_COMPTABLE = [
    # Classe 1 : financement permanent
    ("1111", "Capital social", 1),
    ("1140", "Réserve légale", 1),
    ("1161", "Report à nouveau (solde créditeur)", 1),
    ("1481", "Emprunts auprès des établissements de crédit", 1),
    # Classe 2 : actif immobilisé
    ("2111", "Frais de constitution", 2),
    ("2321", "Bâtiments", 2),
    ("2332", "Matériel et outillage", 2),
    ("2340", "Matériel de transport", 2),
    ("2351", "Mobilier de bureau", 2),
    ("2355", "Matériel informatique", 2),
    # Classe 3 : actif circulant
    ("3111", "Marchandises", 3),
    ("3121", "Matières et fournitures consommables", 3),
    ("3421", "Clients", 3),
    ("3455", "État - TVA récupérable", 3),
    # Classe 4 : passif circulant
    ("4411", "Fournisseurs", 4),
    ("4432", "Rémunérations dues au personnel", 4),
    ("4441", "Caisse nationale de sécurité sociale (CNSS)", 4),
    ("4455", "État - TVA facturée", 4),
    # Classe 5 : trésorerie
    ("5141", "Banques", 5),
    ("5161", "Caisses", 5),
    # Classe 6 : charges
    ("6111", "Achats revendus de marchandises", 6),
    ("6121", "Achats de matières premières", 6),
    ("6122", "Achats de matières et fournitures consommables", 6),
    ("6125", "Achats non stockés de matières et fournitures", 6),
    ("6131", "Locations et charges locatives", 6),
    ("6133", "Entretien et réparations", 6),
    ("6134", "Primes d'assurances", 6),
    ("6136", "Rémunérations d'intermédiaires et honoraires", 6),
    ("6141", "Études, recherches et documentation", 6),
    ("6142", "Transports", 6),
    ("6143", "Déplacements, missions et réceptions", 6),
    ("6144", "Publicité, publications et relations publiques", 6),
    ("6145", "Frais postaux et frais de télécommunications", 6),
    ("6147", "Services bancaires", 6),
    ("6171", "Rémunérations du personnel", 6),
    ("6174", "Charges sociales", 6),
    ("6193", "Dotations d'exploitation aux amortissements des immobilisations", 6),
    ("6311", "Intérêts des emprunts et dettes", 6),
    # Classe 7 : produits
    ("7111", "Ventes de marchandises au Maroc", 7),
    ("7124", "Ventes de services produits au Maroc", 7),
    ("7381", "Intérêts et produits assimilés", 7),
]
 
