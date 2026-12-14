"""Scraper pour Tunisie-Annonce.com (petites annonces formelles et informelles en Tunisie)."""

import re
from typing import Optional

from bs4 import BeautifulSoup

from constants import detect_governorate, extract_tunisian_phones, normalize_text
from scrapers.base import ProgressCallback, ScrapeResult, create_http_session, polite_delay

# Codes officiels des 24 gouvernorats sur Tunisie-Annonce.com
REGION_CODES = {
    "Tunis": "101",
    "Ariana": "102",
    "Ben Arous": "103",
    "Bizerte": "104",
    "Béja": "105",
    "Gabès": "106",
    "Gafsa": "107",
    "Jendouba": "108",
    "Kairouan": "109",
    "Kasserine": "110",
    "Kébili": "111",
    "Le Kef": "112",
    "Mahdia": "113",
    "La Manouba": "114",
    "Médenine": "115",
    "Monastir": "116",
    "Nabeul": "117",
    "Sfax": "118",
    "Sidi Bouzid": "119",
    "Siliana": "120",
    "Sousse": "121",
    "Tataouine": "122",
    "Tozeur": "123",
    "Zaghouan": "124",
}

SECTIONS = [
    "AnnoncesService.asp",
    "AnnoncesAffaire.asp",
    "AnnoncesEmploi.asp",
    "AnnoncesImmobilier.asp",
]


def _keyword_variants(keyword: str) -> list[str]:
    """Génère des variantes/radicaux pour élargir intelligemment la correspondance."""
    norm = normalize_text(keyword)
    tokens = [t for t in re.split(r"\s+", norm) if len(t) >= 3]
    variants = set(tokens)
    for t in tokens:
        if len(t) >= 6:
            variants.add(t[:5])
    # Synonymes métier utiles pour l'agriculture / artisanat
    syn_map = {
        "agriculture": ["agricole", "ferme", "terrain", "olivier", "huile", "tracteur", "irrig"],
        "elevage": ["animaux", "mouton", "vache", "poulet", "volaille", "ferme", "betail"],
        "menuiserie": ["menuisier", "bois", "meuble", "aluminium", "ebeniste"],
        "couture": ["machine a coudre", "tailleur", "broderie", "textile", "vetement"],
        "plombier": ["plomberie", "sanitaire", "chauffage", "depannage"],
    }
    for k, syns in syn_map.items():
        if k in norm:
            variants.update(syns)
    return list(variants)


def scrape_tunisie_annonce(
    keyword: str,
    gouvernorat: str = "",
    ville: str = "",
    max_results: int = 15,
    on_progress: Optional[ProgressCallback] = None,
) -> ScrapeResult:
    """Parcourt les rubriques pertinentes de Tunisie-Annonce.com et extrait les contacts."""
    session = create_http_session()
    items: list[dict] = []
    seen_links: set[str] = set()

    gov_filter = "" if gouvernorat in ("", "Toute la Tunisie") else gouvernorat
    reg_code = REGION_CODES.get(gov_filter, "")
    variants = _keyword_variants(keyword)
    ville_norm = normalize_text(ville)

    base_url = "http://www.tunisie-annonce.com/"
    max_pages_per_section = 3

    try:
        total_steps = len(SECTIONS) * max_pages_per_section
        step = 0

        for section in SECTIONS:
            if len(items) >= max_results:
                break

            for page_num in range(1, max_pages_per_section + 1):
                if len(items) >= max_results:
                    break
                step += 1
                if on_progress:
                    pct = min(90, 5 + int((step / total_steps) * 85))
                    on_progress(pct, f"Analyse de {section} (page {page_num})...")

                params = f"?rech_page_num={page_num}"
                if reg_code:
                    params += f"&rech_cod_reg={reg_code}"

                url = f"{base_url}{section}{params}"
                resp = session.get(url, timeout=15)
                if resp.status_code in (403, 429, 503):
                    return ScrapeResult(
                        source="Tunisie-Annonce.com",
                        items=items,
                        blocked=True,
                        warning="Tunisie-Annonce.com limite temporairement l'accès. Réessayez dans quelques instants.",
                    )
                if resp.status_code != 200:
                    continue

                html = resp.content.decode("windows-1252", errors="ignore")
                soup = BeautifulSoup(html, "lxml")

                # Lignes contenant un lien Details_Annonces (uniquement les lignes feuilles)
                candidate_rows = []
                for tr in soup.find_all("tr"):
                    if tr.find("tr"):
                        continue
                    a = tr.find("a", href=lambda h: h and "Details_Annonces" in h)
                    if not a:
                        continue
                    tds = tr.find_all("td", recursive=False)
                    if not (4 <= len(tds) <= 14):
                        continue
                    href = a["href"]
                    if href in seen_links:
                        continue

                    row_text = tr.get_text(" ", strip=True)
                    if len(row_text) > 280:
                        continue
                    row_norm = normalize_text(row_text)
                    if not any(v in row_norm for v in variants):
                        continue
                    if ville_norm and ville_norm not in row_norm:
                        continue

                    seen_links.add(href)
                    title_text = a.get_text(" ", strip=True)
                    region_text = tds[1].get_text(" ", strip=True) if len(tds) > 1 else ""
                    rubrique_text = tds[3].get_text(" ", strip=True) if len(tds) > 3 else ""
                    if len(region_text) > 50 or len(rubrique_text) > 80:
                        continue
                    candidate_rows.append((href, title_text, region_text, rubrique_text))

                for href, title_text, region_text, rubrique_text in candidate_rows:
                    if len(items) >= max_results:
                        break

                    detail_url = f"{base_url}{href.lstrip('/')}"
                    polite_delay(0.35, 0.7)

                    phone = ""
                    full_title = title_text
                    full_loc = region_text
                    full_desc = ""

                    try:
                        d_resp = session.get(detail_url, timeout=12)
                        if d_resp.status_code == 200:
                            d_html = d_resp.content.decode("windows-1252", errors="ignore")
                            d_soup = BeautifulSoup(d_html, "lxml")

                            # Numéros via span.da_contact_value
                            contact_spans = d_soup.find_all("span", class_="da_contact_value")
                            for sp in contact_spans:
                                phones = extract_tunisian_phones(sp.get_text(" ", strip=True))
                                if phones:
                                    phone = phones[0]
                                    break

                            # Localisation précise
                            for tr_d in d_soup.find_all("tr"):
                                txt_d = tr_d.get_text(" ", strip=True)
                                if txt_d.startswith("Localisation") and len(txt_d) < 160:
                                    full_loc = txt_d.replace("Localisation", "").strip()
                                elif txt_d.startswith("Texte") and len(txt_d) < 800:
                                    full_desc = txt_d.replace("Texte", "", 1).strip()

                            if not phone:
                                phones_body = extract_tunisian_phones(full_desc)
                                if phones_body:
                                    phone = phones_body[0]

                            # Titre complet depuis la balise <title> ou titre annonce
                            h_title = d_soup.find("td", class_="da_entete")
                            if h_title:
                                full_title = h_title.get_text(" ", strip=True) or full_title
                    except Exception:
                        pass

                    gov_detected = detect_governorate(full_loc, fallback=gov_filter)
                    ville_detected = region_text if region_text != gov_detected else ville

                    desc_short = re.sub(r"\s+", " ", full_desc).strip()[:110]
                    act_parts = [p for p in [rubrique_text, full_title[:70], desc_short] if p]

                    items.append(
                        {
                            "nom": full_title[:140],
                            "activite": " — ".join(act_parts)[:160],
                            "gouvernorat": gov_detected,
                            "ville": ville_detected,
                            "telephone": phone,
                            "url_source": detail_url,
                        }
                    )

                polite_delay(0.3, 0.6)

    except Exception as exc:
        return ScrapeResult(
            source="Tunisie-Annonce.com",
            items=items,
            warning=f"Erreur temporaire sur Tunisie-Annonce.com ({str(exc)[:90]}).",
        )

    return ScrapeResult(source="Tunisie-Annonce.com", items=items)
