"""The chart of accounts seeded into a new database (simplified French PCG)."""

# simplified French PCG (plan comptable général)
CHART = [
    ("101", "Capital", "equity"),
    ("120", "Résultat de l'exercice (bénéfice)", "equity"),
    ("129", "Résultat de l'exercice (perte)", "equity"),
    ("164", "Emprunts", "liability"),
    ("401", "Fournisseurs", "liability"),
    ("411", "Clients", "asset"),
    ("445", "État : TVA", "liability"),
    ("44566", "TVA déductible", "asset"),
    ("44571", "TVA collectée", "liability"),
    ("512", "Banque", "asset"),
    ("530", "Caisse", "asset"),
    ("601", "Achats de marchandises", "expense"),
    ("606", "Fournitures et petit équipement", "expense"),
    ("613", "Loyers", "expense"),
    ("616", "Assurances", "expense"),
    ("623", "Publicité", "expense"),
    ("625", "Déplacements", "expense"),
    ("626", "Frais postaux et télécom", "expense"),
    ("641", "Salaires", "expense"),
    ("706", "Prestations de services", "revenue"),
    ("707", "Ventes de marchandises", "revenue"),
    ("758", "Produits divers", "revenue"),
]
