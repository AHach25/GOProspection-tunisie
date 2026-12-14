"""Scraper pour Affare.tn (petites annonces tunisiennes)."""

import json
import re
from typing import Optional
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from constants import detect_governorate, extract_tunisian_phones, normalize_text
from scrapers.base import ProgressCallback, ScrapeResult, create_http_session, polite_delay

AFFARE_GOV_SLUGS = {
    "Ariana": "ariana",
    "Béja": "beja",
    "Ben Arous": "ben-arous",
    "Bizerte": "bizerte",
    "Gabès": "gabes",
    "Gafsa": "gafsa",
    "Jendouba": "jendouba",
    "Kairouan": "kairouan",
    "Kasserine": "kasserine",
    "Kébili": "kebili",
    "Le Kef": "le-kef",
    "Mahdia": "mahdia",
    "La Manouba": "la-manouba",
    "Médenine": "medenine",
    "Monastir": "monastir",
    "Nabeul": "nabeul",
    "Sfax": "sfax",
    "Sidi Bouzid": "sidi-bouzid",
    "Siliana": "siliana",
    "Sousse": "sousse",
    "Tataouine": "tataouine",
    "Tozeur": "tozeur",
    "Tunis": "tunis",
    "Zaghouan": "zaghouan",
}

AFFARE_CATEGORIES = [
    "emploi-formation-service",
    "equipements-maison-a-vendre",
    "autres",
    "a-vendre",
]


def _extract_ox(html: str) -> dict:
    soup = BeautifulSoup(html, "lxml")
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return {}
    try:
        data = json.loads(script.string)
        return data.get("props", {}).get("pageProps", {}).get("ox", {}) or {}
    except json.JSONDecodeError:
        return {}


def scrape_affare(
    keyword: str,
    gouvernorat: str = "",
    ville: str = "",
    max_results: int = 15,
    on_progress: Optional[ProgressCallback] = None,
) -> ScrapeResult:
    """Collecte des annonces et contacts sur Affare.tn."""
    session = create_http_session()
    items: list[dict] = []
    seen_ids: set[str] = set()

    gov_filter = "" if gouvernorat in ("", "Toute la Tunisie") else gouvernorat
    region_slug = AFFARE_GOV_SLUGS.get(gov_filter, "tunisie")
    kw_norm = normalize_text(keyword)
    ville_norm = normalize_text(ville)

    # Radicaux utiles (ex: menuiserie -> menuis, plomberie -> plomb)
    kw_tokens = [t[:5] if len(t) >= 6 else t for t in re.split(r"\s+", kw_norm) if len(t) >= 3]

    try:
        candidates: list[dict] = []
        for idx, cat_slug in enumerate(AFFARE_CATEGORIES):
            if len(candidates) >= max_results * 2:
                break
            if on_progress:
                pct = 10 + int(((idx + 1) / len(AFFARE_CATEGORIES)) * 35)
                on_progress(pct, f"Recherche sur Affare.tn ({cat_slug})...")

            url = f"https://www.affare.tn/petites-annonces/{region_slug}/{cat_slug}?recherche={quote_plus(keyword)}"
            resp = session.get(url, timeout=15)
            if resp.status_code in (403, 429, 503):
                return ScrapeResult(
                    source="Affare.tn",
                    items=items,
                    blocked=True,
                    warning="Affare.tn limite temporairement les requêtes. Réessayez dans quelques instants.",
                )
            if resp.status_code != 200:
                continue

            ox = _extract_ox(resp.text)
            annonces_obj = ox.get("annonces") or {}
            liste = annonces_obj.get("listeAnnonces") or []
            for ad in liste:
                ad_id = str(ad.get("id") or "")
                slogan = (ad.get("slogan") or "").strip()
                if not ad_id or not slogan or ad_id in seen_ids:
                    continue
                titre_norm = normalize_text(ad.get("titre") or "")
                # Priorise les annonces dont le titre correspond au mot-clé
                score = 2 if any(tok in titre_norm for tok in kw_tokens) else 1
                seen_ids.add(ad_id)
                candidates.append({"ad": ad, "score": score})

            polite_delay(0.25, 0.5)

        # Trie pour traiter d'abord celles dont le titre contient le mot-clé
        candidates.sort(key=lambda x: x["score"], reverse=True)
        to_visit = candidates[: max_results * 2]

        for idx, cand in enumerate(to_visit):
            if len(items) >= max_results:
                break
            ad = cand["ad"]
            slogan = ad.get("slogan", "")
            detail_url = f"https://www.affare.tn/annonce/{slogan}"

            if on_progress:
                pct = 45 + int(((idx + 1) / max(1, len(to_visit))) * 50)
                on_progress(pct, f"Lecture annonce {len(items) + 1}/{max_results}...")

            polite_delay(0.3, 0.65)
            try:
                d_resp = session.get(detail_url, timeout=12)
                if d_resp.status_code != 200:
                    continue
                ox_det = _extract_ox(d_resp.text)
                det = ox_det.get("annonce") or {}
                if not det:
                    continue

                titre = (det.get("titre") or ad.get("titre") or "").strip()
                desc = (det.get("description") or "").strip()
                cat_nom = ((det.get("categorie") or {}).get("nom") or "").strip()
                user_nom = ((det.get("user") or {}).get("nom") or "").strip()

                region = det.get("region") or {}
                del_nom = (region.get("nom") or "").strip()
                gov_nom = ((region.get("ville") or {}).get("nom") or "").strip()

                if ville_norm:
                    loc_blob = normalize_text(f"{del_nom} {gov_nom} {titre} {desc}")
                    if ville_norm not in loc_blob:
                        continue

                raw_phone = str(det.get("numero") or det.get("numeroWhatsApp") or "")
                phones = extract_tunisian_phones(f"{raw_phone} {desc}")
                phone = phones[0] if phones else ""

                # Si la recherche ne porte pas sur l'immobilier, évite le bruit purement résidentiel sauf titre pertinent
                if cand["score"] == 1 and "immobilier" in normalize_text(cat_nom) and not any(
                    k in kw_norm for k in ("terrain", "ferme", "local", "bureau", "appartement", "maison", "depot", "entrepot")
                ):
                    text_blob = normalize_text(f"{titre} {desc}")
                    if not any(tok in text_blob for tok in kw_tokens):
                        continue

                display_name = (
                    f"{user_nom} — {titre[:55]}"
                    if user_nom and len(user_nom) > 2
                    else titre
                )
                activite = f"{cat_nom} — {titre[:85]}".strip(" —") if cat_nom else titre

                items.append(
                    {
                        "nom": re.sub(r"\s+", " ", display_name)[:140],
                        "activite": activite[:140],
                        "gouvernorat": detect_governorate(f"{gov_nom} {del_nom}", fallback=gov_filter),
                        "ville": del_nom or ville,
                        "telephone": phone,
                        "url_source": detail_url,
                    }
                )
            except Exception:
                continue

    except Exception as exc:
        return ScrapeResult(
            source="Affare.tn",
            items=items,
            warning=f"Erreur temporaire sur Affare.tn ({str(exc)[:90]}).",
        )

    return ScrapeResult(source="Affare.tn", items=items)
