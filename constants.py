"""Constantes métier et utilitaires de nettoyage pour la prospection en Tunisie."""

import re
import unicodedata
from typing import Optional

GOUVERNORATS_TUNISIE = [
    "Ariana",
    "Béja",
    "Ben Arous",
    "Bizerte",
    "Gabès",
    "Gafsa",
    "Jendouba",
    "Kairouan",
    "Kasserine",
    "Kébili",
    "Le Kef",
    "Mahdia",
    "La Manouba",
    "Médenine",
    "Monastir",
    "Nabeul",
    "Sfax",
    "Sidi Bouzid",
    "Siliana",
    "Sousse",
    "Tataouine",
    "Tozeur",
    "Tunis",
    "Zaghouan",
]

STATUTS_PROSPECTION = [
    "Nouveau",
    "À appeler",
    "Contacté",
    "Intéressé",
    "Non intéressé",
]

CATEGORIES_PROSPECTION = [
    "Agriculture",
    "Services",
    "Commerce",
    "Production/Artisanat",
]

SOURCES_DISPONIBLES = [
    "Pages Jaunes",
    "Affare.tn",
    "Tunisie-Annonce.com",
    "Google Maps",
    "Tayara.tn",
    "Facebook Apify",
    "Instagram Apify",
    "TikTok Apify",
]

DEFAULT_WHATSAPP_TEMPLATE = (
    "Bonjour, nous accompagnons les professionnels de {activite} pour financer "
    "et développer leur projet avec Advans Tunisie. Seriez-vous disponible pour un bref échange ?"
)

# Coordonnées GPS (latitude, longitude) des 24 gouvernorats et grandes délégations de Tunisie
GOVERNORATE_COORDS = {
    "Ariana": (36.8665, 10.1647),
    "Béja": (36.7256, 9.1817),
    "Ben Arous": (36.7531, 10.2189),
    "Bizerte": (37.2744, 9.8739),
    "Gabès": (33.8815, 10.0982),
    "Gafsa": (34.4250, 8.7842),
    "Jendouba": (36.5011, 8.7802),
    "Kairouan": (35.6781, 10.0963),
    "Kasserine": (35.1676, 8.8365),
    "Kébili": (33.7044, 8.9690),
    "Le Kef": (36.1742, 8.7049),
    "Mahdia": (35.5047, 11.0622),
    "La Manouba": (36.8080, 10.0972),
    "Médenine": (33.3549, 10.5055),
    "Monastir": (35.7643, 10.8113),
    "Nabeul": (36.4561, 10.7376),
    "Sfax": (34.7406, 10.7603),
    "Sidi Bouzid": (35.0382, 9.4849),
    "Siliana": (36.0849, 9.3708),
    "Sousse": (35.8256, 10.6084),
    "Tataouine": (32.9297, 10.4518),
    "Tozeur": (33.9197, 8.1335),
    "Tunis": (36.8065, 10.1815),
    "Zaghouan": (36.4029, 10.1429),
}

CITY_COORDS = {
    "carthage": (36.8529, 10.3233),
    "jardins de carthage": (36.8632, 10.2944),
    "la marsa": (36.8764, 10.3253),
    "sidi daoud": (36.8794, 10.2903),
    "l aouina": (36.8548, 10.2587),
    "aouina": (36.8548, 10.2587),
    "le bardo": (36.8092, 10.1406),
    "el menzah": (36.8428, 10.1746),
    "lac": (36.8358, 10.2377),
    "el kram": (36.8336, 10.3156),
    "la goulette": (36.8183, 10.3050),
    "la soukra": (36.8855, 10.2442),
    "ennasr": (36.8614, 10.1631),
    "borj louzir": (36.8780, 10.2008),
    "raoued": (36.9539, 10.1930),
    "el mourouj": (36.7330, 10.2072),
    "rades": (36.7681, 10.2753),
    "hammam lif": (36.7308, 10.3275),
    "bou mhel": (36.7167, 10.3000),
    "megrine": (36.7688, 10.2367),
    "hammamet": (36.4000, 10.6167),
    "kelibia": (36.8476, 11.0939),
    "korba": (36.5786, 10.8586),
    "soliman": (36.6964, 10.4917),
    "hammam sousse": (35.8609, 10.6031),
    "msaken": (35.7292, 10.5808),
    "sakiet ezzit": (34.7975, 10.7747),
    "djerba": (33.8076, 10.8451),
    "houmt souk": (33.8758, 10.8575),
    "zarzis": (33.5040, 11.1122),
    "ben guerdane": (33.1378, 11.2197),
    "moknine": (35.6297, 10.9006),
    "jemmal": (35.6223, 10.7570),
    "ksar hellal": (35.6477, 10.8905),
    "el jem": (35.3000, 10.7167),
    "metlaoui": (34.3208, 8.4017),
    "douz": (33.4663, 9.0203),
    "nefta": (33.8731, 7.8777),
    "tabarka": (36.9544, 8.7581),
    "mezzouna": (34.5764, 9.8406),
    "regueb": (34.8639, 9.7869),
    "meknassy": (34.6042, 9.6056),
    "jelma": (35.2731, 9.4239),
    "bir el hafey": (34.9317, 9.1931),
    "essakba": (35.0150, 9.4600),
}

# Mots-clés pour le classement automatique par catégorie
CATEGORY_KEYWORDS = {
    "Agriculture": [
        "agri", "ferme", "elevage", "élevage", "mouton", "vache", "bovin",
        "ovin", "volaille", "poulet", "apicult", "miel", "olivier", "olive",
        "huile d'olive", "huilerie", "pepinier", "pépinière", "serre",
        "tracteur", "irrig", "semence", "engrais", "recolte", "récolte",
        "lait", "fromage fermier", "maraich", "arboric", "datte", "palmier",
        "peche", "pêche", "aquacul", "jardinage", "paysagiste", "bétail",
        "betail", "fourrage", "foin", "brebis", "chèvre", "chevre",
    ],
    "Production/Artisanat": [
        "menuis", "bois", "ebenist", "ébénist", "couture", "tailleur",
        "confection", "textile", "broderie", "tricot", "tissage", "tapis",
        "forgeron", "ferronn", "soudure", "soudeur", "aluminium", "alu",
        "pvc", "metall", "métall", "poterie", "ceramique", "céramique",
        "cuir", "maroquinerie", "chaussure", "atelier", "usine", "fabrique",
        "manufact", "production", "artisan", "sculpture", "marbre",
        "granit", "boulanger", "patisser", "pâtisser", "imprimerie",
        "serigraphie", "sérigraphie", "emballage", "plastique", "transformation",
    ],
    "Commerce": [
        "vente", "vend", "magasin", "boutique", "commerce", "grossiste",
        "gros", "detail", "détail", "superette", "supérette", "epicerie",
        "épicerie", "alimentation", "quincaillerie", "droguerie", "librairie",
        "fleuriste", "bijouterie", "parfumerie", "pret a porter", "prêt à porter",
        "vetement", "vêtement", "meuble", "electromenager", "électroménager",
        "informatique", "telephone", "téléphone", "piece auto", "pièce auto",
        "pieces de rechange", "pièces de rechange", "depot", "dépôt", "showroom",
        "distributeur", "import", "export", "negoce", "négoce", "marchand",
        "boucherie", "poissonnerie", "primeur", "fourniture",
    ],
    "Services": [
        "plomb", "electri", "électri", "climatisation", "clim", "froid",
        "chauffage", "reparation", "réparation", "depannage", "dépannage",
        "entretien", "maintenance", "nettoyage", "lavage", "mecanique",
        "mécanique", "garage", "tolerie", "tôlerie", "peinture", "macon",
        "maçon", "batiment", "bâtiment", "construction", "renovation",
        "rénovation", "carrelage", "etancheite", "étanchéité", "transport",
        "demenagement", "déménagement", "livraison", "location", "coiffure",
        "esthetique", "esthétique", "beaute", "beauté", "restaurant", "cafe",
        "café", "traiteur", "photographe", "informatique service", "developpement",
        "développement", "comptab", "assurance", "agence", "cabinet",
        "formation", "ecole", "école", "garderie", "serrurier", "vitrier",
        "jardinier", "securite", "sécurité", "gardiennage",
    ],
}


def normalize_text(text: str) -> str:
    """Supprime les accents et met en minuscules pour la comparaison."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.lower()).strip()


def classify_category(keyword: str = "", title: str = "", activity: str = "") -> str:
    """Classe automatiquement un prospect dans l'une des 4 catégories."""
    combined = normalize_text(f"{keyword} {title} {activity}")
    scores = {cat: 0 for cat in CATEGORIES_PROSPECTION}

    for cat, words in CATEGORY_KEYWORDS.items():
        for word in words:
            w_norm = normalize_text(word)
            if w_norm and w_norm in combined:
                # Donne plus de poids si le mot correspond au mot-clé recherché
                scores[cat] += 2 if w_norm in normalize_text(keyword) else 1

    best_cat = max(scores, key=scores.get)
    if scores[best_cat] > 0:
        return best_cat
    return "Services"


def extract_tunisian_phones(raw_text: str) -> list[str]:
    """
    Extrait et formate proprement les numéros de téléphone tunisiens (8 chiffres).
    Retourne une liste de numéros uniques au format 'XX XXX XXX'.
    """
    if not raw_text:
        return []

    # Nettoie les préfixes internationaux (+216, 00216) tout en préservant les séparateurs
    cleaned = re.sub(r"(?:\+|00)\s*216[\s.\-/]*", " ", str(raw_text))
    # Capture des séquences de chiffres éventuellement séparées par espace/tiret/point
    candidates = re.findall(r"(?<!\d)(?:[234579]\d(?:[\s.\-/]*\d){6})(?!\d)", cleaned)

    found = []
    seen = set()
    for cand in candidates:
        digits = re.sub(r"\D", "", cand)
        if len(digits) == 8 and digits[0] in {"2", "3", "4", "5", "7", "9"}:
            # Filtre les faux positifs évidents (ex: 20000000 ou séquences répétitives)
            if len(set(digits)) <= 2:
                continue
            formatted = f"{digits[:2]} {digits[2:5]} {digits[5:]}"
            if digits not in seen:
                seen.add(digits)
                found.append(formatted)
    return found


def format_single_phone(raw_text: str) -> str:
    """Retourne le premier numéro tunisien valide formaté 'XX XXX XXX', ou ''."""
    phones = extract_tunisian_phones(raw_text)
    return phones[0] if phones else ""


def phone_digits_only(phone: str) -> str:
    """Retourne uniquement les 8 chiffres pour la déduplication."""
    if not phone:
        return ""
    digits = re.sub(r"\D", "", phone)
    if digits.startswith("216") and len(digits) == 11:
        digits = digits[3:]
    elif digits.startswith("00216") and len(digits) == 13:
        digits = digits[5:]
    return digits if len(digits) == 8 else ""


# Délégations et grandes villes -> Gouvernorat exact (évite les faux classements)
CITY_TO_GOVERNORATE = {
    "carthage": "Tunis",
    "la marsa": "Tunis",
    "marsa": "Tunis",
    "le bardo": "Tunis",
    "bardo": "Tunis",
    "el menzah": "Tunis",
    "menzah": "Tunis",
    "l aouina": "Tunis",
    "aouina": "Tunis",
    "lac": "Tunis",
    "les berges du lac": "Tunis",
    "el kram": "Tunis",
    "kram": "Tunis",
    "la goulette": "Tunis",
    "sidi daoud": "Tunis",
    "jardins de carthage": "Tunis",
    "bab bhar": "Tunis",
    "ezzouhour": "Tunis",
    "cite el khadra": "Tunis",
    "montplaisir": "Tunis",
    "centre urbain nord": "Tunis",
    "la soukra": "Ariana",
    "soukra": "Ariana",
    "ennasr": "Ariana",
    "cite ennasr": "Ariana",
    "borj louzir": "Ariana",
    "raoued": "Ariana",
    "el ghazela": "Ariana",
    "el mourouj": "Ben Arous",
    "mourouj": "Ben Arous",
    "rades": "Ben Arous",
    "hammam lif": "Ben Arous",
    "bou mhel": "Ben Arous",
    "megrine": "Ben Arous",
    "ezzahra": "Ben Arous",
    "nouvelle medina": "Ben Arous",
    "hammamet": "Nabeul",
    "kelibia": "Nabeul",
    "korba": "Nabeul",
    "dar chaabane": "Nabeul",
    "grombalia": "Nabeul",
    "soliman": "Nabeul",
    "menzel temime": "Nabeul",
    "hammam sousse": "Sousse",
    "kantaoui": "Sousse",
    "msaken": "Sousse",
    "kalâa kebira": "Sousse",
    "kalaa kebira": "Sousse",
    "akouda": "Sousse",
    "sakiet ezzit": "Sfax",
    "sakiet eddaier": "Sfax",
    "thyna": "Sfax",
    "gremda": "Sfax",
    "mahres": "Sfax",
    "djerba": "Médenine",
    "houmt souk": "Médenine",
    "midoun": "Médenine",
    "zarzis": "Médenine",
    "ben guerdane": "Médenine",
    "moknine": "Monastir",
    "jemmal": "Monastir",
    "ksar hellal": "Monastir",
    "sahline": "Monastir",
    "teboulba": "Monastir",
    "menzel bourguiba": "Bizerte",
    "ras jebel": "Bizerte",
    "mateur": "Bizerte",
    "el jem": "Mahdia",
    "chebba": "Mahdia",
    "ksour essef": "Mahdia",
    "metlaoui": "Gafsa",
    "douz": "Kébili",
    "nefta": "Tozeur",
    "tabarka": "Jendouba",
    "ain draham": "Jendouba",
    "medjez el bab": "Béja",
    "oued ellil": "La Manouba",
    "douar hicher": "La Manouba",
    "mornaguia": "La Manouba",
    "regueb": "Sidi Bouzid",
    "meknassy": "Sidi Bouzid",
    "jelma": "Sidi Bouzid",
    "bir el hafey": "Sidi Bouzid",
}


def detect_governorate(text: str, fallback: str = "") -> str:
    """Détecte le gouvernorat tunisien dans un texte ou retourne le fallback."""
    norm = normalize_text(text)
    if norm:
        for gov in GOUVERNORATS_TUNISIE:
            gov_norm = normalize_text(gov)
            # Gestion de variantes fréquentes
            variants = [gov_norm]
            if gov_norm == "la manouba":
                variants.append("manouba")
            elif gov_norm == "le kef":
                variants.append("kef")
            elif gov_norm == "ben arous":
                variants.append("benarous")
            elif gov_norm == "sidi bouzid":
                variants.append("sidibouzid")

            for v in variants:
                if re.search(rf"\b{re.escape(v)}\b", norm):
                    return gov

        # Vérifie ensuite les grandes villes / délégations connues
        for city, gov in CITY_TO_GOVERNORATE.items():
            if re.search(rf"\b{re.escape(city)}\b", norm):
                return gov
    return fallback if fallback in GOUVERNORATS_TUNISIE else (fallback or "Non précisé")


def geolocate_prospect(
    url_source: str = "", gouvernorat: str = "", ville: str = "", prospect_id: int = 0
) -> dict[str, object]:
    """
    Détermine les coordonnées (lat, lng) d'un prospect pour la Carte Terrain :
      1. Extrait !3d<lat>!4d<lng> depuis l'URL Google Maps si disponible (précision exacte)
      2. Sinon recherche la ville/délégation tunisienne
      3. Sinon utilise le centre du gouvernorat (avec léger décalage pour éviter les superpositions)
    """
    import math

    if url_source:
        m = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", url_source)
        if m:
            lat, lng = float(m.group(1)), float(m.group(2))
            if 30.0 <= lat <= 38.0 and 7.0 <= lng <= 12.0:
                return {"lat": lat, "lng": lng, "exact": True}

    base = None
    norm_ville = normalize_text(ville)
    if norm_ville:
        for city, coords in CITY_COORDS.items():
            if city in norm_ville:
                base = coords
                break

    if not base and gouvernorat in GOVERNORATE_COORDS:
        base = GOVERNORATE_COORDS[gouvernorat]

    if not base:
        base = (35.8256, 10.1815)  # Centre Tunisie par défaut

    # Léger décalage déterministe en spirale pour distinguer les marqueurs d'une même ville
    angle = (prospect_id * 137.5) * math.pi / 180.0
    radius = 0.004 + (prospect_id % 7) * 0.0022
    return {
        "lat": round(base[0] + math.sin(angle) * radius, 5),
        "lng": round(base[1] + math.cos(angle) * radius, 5),
        "exact": False,
    }
