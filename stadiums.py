"""Città dello stadio per squadra (nomi football-data.co.uk) -> (città, codice paese ISO)."""
C = {}
def add(cc, d):
    for k, v in d.items():
        C[k] = (v, cc)

add("GB", {"Arsenal": "London", "Aston Villa": "Birmingham", "Bournemouth": "Bournemouth", "Brentford": "London",
    "Brighton": "Brighton", "Burnley": "Burnley", "Chelsea": "London", "Coventry": "Coventry", "Crystal Palace": "London",
    "Everton": "Liverpool", "Fulham": "London", "Hull": "Kingston upon Hull", "Ipswich": "Ipswich", "Leeds": "Leeds",
    "Leicester": "Leicester", "Liverpool": "Liverpool", "Luton": "Luton", "Man City": "Manchester", "Man United": "Manchester",
    "Newcastle": "Newcastle upon Tyne", "Norwich": "Norwich", "Nott'm Forest": "Nottingham", "Sheffield United": "Sheffield",
    "Southampton": "Southampton", "Sunderland": "Sunderland", "Tottenham": "London", "Watford": "Watford",
    "West Brom": "West Bromwich", "West Ham": "London", "Wolves": "Wolverhampton"})
add("ES", {"Alaves": "Vitoria-Gasteiz", "Almeria": "Almería", "Ath Bilbao": "Bilbao", "Ath Madrid": "Madrid", "Barcelona": "Barcelona",
    "Betis": "Sevilla", "Cadiz": "Cádiz", "Celta": "Vigo", "Eibar": "Eibar", "Elche": "Elche", "Espanol": "Barcelona",
    "Getafe": "Getafe", "Girona": "Girona", "Granada": "Granada", "Huesca": "Huesca", "La Coruna": "A Coruña",
    "Las Palmas": "Las Palmas de Gran Canaria", "Leganes": "Leganés", "Levante": "Valencia", "Malaga": "Málaga",
    "Mallorca": "Palma", "Osasuna": "Pamplona", "Oviedo": "Oviedo", "Real Madrid": "Madrid", "Santander": "Santander",
    "Sevilla": "Sevilla", "Sociedad": "San Sebastián", "Valencia": "Valencia", "Valladolid": "Valladolid",
    "Vallecano": "Madrid", "Villarreal": "Villarreal"})
add("IT", {"Atalanta": "Bergamo", "Benevento": "Benevento", "Bologna": "Bologna", "Cagliari": "Cagliari", "Como": "Como",
    "Cremonese": "Cremona", "Crotone": "Crotone", "Empoli": "Empoli", "Fiorentina": "Firenze", "Frosinone": "Frosinone",
    "Genoa": "Genova", "Inter": "Milano", "Juventus": "Torino", "Lazio": "Roma", "Lecce": "Lecce", "Milan": "Milano",
    "Monza": "Monza", "Napoli": "Napoli", "Parma": "Parma", "Pisa": "Pisa", "Roma": "Roma", "Salernitana": "Salerno",
    "Sampdoria": "Genova", "Sassuolo": "Reggio Emilia", "Spezia": "La Spezia", "Torino": "Torino", "Udinese": "Udine",
    "Venezia": "Venezia", "Verona": "Verona"})
add("DE", {"Augsburg": "Augsburg", "Bayern Munich": "München", "Bielefeld": "Bielefeld", "Bochum": "Bochum",
    "Darmstadt": "Darmstadt", "Dortmund": "Dortmund", "Ein Frankfurt": "Frankfurt am Main", "Elversberg": "Neunkirchen",
    "FC Koln": "Köln", "Freiburg": "Freiburg im Breisgau", "Greuther Furth": "Fürth", "Hamburg": "Hamburg",
    "Heidenheim": "Heidenheim an der Brenz", "Hertha": "Berlin", "Hoffenheim": "Sinsheim", "Holstein Kiel": "Kiel",
    "Leverkusen": "Leverkusen", "M'gladbach": "Mönchengladbach", "Mainz": "Mainz", "Paderborn": "Paderborn",
    "RB Leipzig": "Leipzig", "Schalke 04": "Gelsenkirchen", "St Pauli": "Hamburg", "Stuttgart": "Stuttgart",
    "Union Berlin": "Berlin", "Werder Bremen": "Bremen", "Wolfsburg": "Wolfsburg"})
add("FR", {"Ajaccio": "Ajaccio", "Angers": "Angers", "Auxerre": "Auxerre", "Bordeaux": "Bordeaux", "Brest": "Brest",
    "Clermont": "Clermont-Ferrand", "Dijon": "Dijon", "Le Havre": "Le Havre", "Le Mans": "Le Mans", "Lens": "Lens",
    "Lille": "Lille", "Lorient": "Lorient", "Lyon": "Lyon", "Marseille": "Marseille", "Metz": "Metz",
    "Montpellier": "Montpellier", "Nantes": "Nantes", "Nice": "Nice", "Nimes": "Nîmes", "Paris FC": "Paris",
    "Paris SG": "Paris", "Reims": "Reims", "Rennes": "Rennes", "St Etienne": "Saint-Étienne", "Strasbourg": "Strasbourg",
    "Toulouse": "Toulouse", "Troyes": "Troyes"})
add("MC", {"Monaco": "Monaco"})
add("NL", {"AZ Alkmaar": "Alkmaar", "Ajax": "Amsterdam", "Almere City": "Almere", "Cambuur": "Leeuwarden",
    "Den Haag": "Den Haag", "Excelsior": "Rotterdam", "FC Emmen": "Emmen", "Feyenoord": "Rotterdam",
    "For Sittard": "Sittard", "Go Ahead Eagles": "Deventer", "Groningen": "Groningen", "Heerenveen": "Heerenveen",
    "Heracles": "Almelo", "NAC Breda": "Breda", "Nijmegen": "Nijmegen", "PSV Eindhoven": "Eindhoven",
    "Sparta Rotterdam": "Rotterdam", "Telstar": "IJmuiden", "Twente": "Enschede", "Utrecht": "Utrecht",
    "VVV Venlo": "Venlo", "Vitesse": "Arnhem", "Volendam": "Volendam", "Waalwijk": "Waalwijk", "Willem II": "Tilburg",
    "Zwolle": "Zwolle"})
add("PT", {"AVS": "Vila das Aves", "Academico Viseu": "Viseu", "Alverca": "Alverca do Ribatejo", "Arouca": "Arouca",
    "Belenenses": "Lisboa", "Benfica": "Lisboa", "Boavista": "Porto", "Casa Pia": "Lisboa", "Chaves": "Chaves",
    "Estoril": "Estoril", "Estrela": "Amadora", "Famalicao": "Vila Nova de Famalicão", "Farense": "Faro",
    "Gil Vicente": "Barcelos", "Guimaraes": "Guimarães", "Maritimo": "Funchal", "Moreirense": "Guimarães",
    "Nacional": "Funchal", "Pacos Ferreira": "Paços de Ferreira", "Portimonense": "Portimão", "Porto": "Porto",
    "Rio Ave": "Vila do Conde", "Santa Clara": "Ponta Delgada", "Sp Braga": "Braga", "Sp Lisbon": "Lisboa",
    "Tondela": "Tondela", "Vizela": "Vizela"})
