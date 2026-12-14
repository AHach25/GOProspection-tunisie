"""Connecteur Apify pour la collecte sur Facebook Pages, Instagram et TikTok."""

import re
import time
from typing import Any, Optional

import requests

from constants import detect_governorate, extract_tunisian_phones
from scrapers.base import ProgressCallback, ScrapeResult

APIFY_BASE_URL = "https://api.apify.com/v2"

APIFY_ACTORS = {
    "Facebook Apify": "apify~facebook-search-scraper",
    "Instagram Apify": "apify~instagram-search-scraper",
    "TikTok Apify": "clockworks~tiktok-scraper",
}


def _build_actor_input(
    source_name: str, keyword: str, gouvernorat: str, ville: str, max_results: int
) -> dict[str, Any]:
    gov_filter = "" if gouvernorat in ("", "Toute la Tunisie") else gouvernorat
    location = ville or gov_filter or "Tunisie"
    query_str = f"{keyword} {location}".strip()

    if source_name == "Facebook Apify":
        return {
            "categories": [keyword],
            "locations": [location],
            "searchType": "pages-google",
            "resultsLimit": max_results,
        }
    if source_name == "Instagram Apify":
        return {
            "search": query_str,
            "searchType": "user",
            "searchLimit": max_results,
        }
    # TikTok Apify (clockworks~tiktok-scraper)
    return {
        "searchQueries": [query_str],
        "searchSection": "/user",
        "resultsPerPage": max_results,
    }


def _parse_apify_item(
    source_name: str,
    raw: dict[str, Any],
    keyword: str,
    fallback_gov: str,
    fallback_ville: str,
) -> Optional[dict]:
    """Convertit un objet JSON Apify en format standard de prospect."""
    if not isinstance(raw, dict):
        return None

    author_meta = raw.get("authorMeta") if isinstance(raw.get("authorMeta"), dict) else {}

    nom = (
        raw.get("name")
        or raw.get("pageName")
        or raw.get("title")
        or raw.get("fullName")
        or author_meta.get("nickName")
        or raw.get("username")
        or author_meta.get("name")
        or ""
    )
    nom = re.sub(r"\s+", " ", str(nom)).strip()
    if not nom:
        return None

    categories = raw.get("categories")
    if isinstance(categories, list):
        cat_str = ", ".join(str(c) for c in categories if c)
    else:
        cat_str = str(raw.get("category") or "")

    bio_parts = [
        cat_str,
        str(raw.get("about") or ""),
        str(raw.get("biography") or ""),
        str(raw.get("bio") or ""),
        str(author_meta.get("signature") or ""),
        str(raw.get("signature") or ""),
        str(raw.get("text") or ""),
        str(raw.get("caption") or ""),
    ]
    bio_text = re.sub(r"\s+", " ", " ".join(p for p in bio_parts if p)).strip()

    raw_phone_fields = " ".join(
        str(raw.get(k) or "")
        for k in ("phone", "whatsapp", "contactPhone", "telephone", "email")
    )
    all_text_for_phone = f"{raw_phone_fields} {bio_text} {raw.get('externalUrl', '')}"
    phones = extract_tunisian_phones(all_text_for_phone)
    phone = phones[0] if phones else ""

    loc_raw = " ".join(
        str(x or "")
        for x in (
            raw.get("address"),
            raw.get("city"),
            raw.get("locationName"),
            raw.get("location"),
        )
    )
    gov_detected = detect_governorate(f"{loc_raw} {bio_text} {nom}", fallback=fallback_gov)
    ville_clean = str(raw.get("city") or raw.get("locationName") or fallback_ville or "").strip()

    url_source = (
        raw.get("facebookUrl")
        or raw.get("pageUrl")
        or raw.get("url")
        or raw.get("webVideoUrl")
        or author_meta.get("profileUrl")
        or ""
    )
    if not url_source and raw.get("username"):
        if source_name == "Instagram Apify":
            url_source = f"https://www.instagram.com/{raw['username']}/"
        elif source_name == "TikTok Apify":
            url_source = f"https://www.tiktok.com/@{raw['username']}"

    activite = bio_text[:140] if bio_text else keyword
    return {
        "nom": nom[:140],
        "activite": activite,
        "gouvernorat": gov_detected,
        "ville": ville_clean[:100],
        "telephone": phone,
        "url_source": str(url_source)[:500],
    }


def scrape_apify_source(
    source_name: str,
    api_token: str,
    keyword: str,
    gouvernorat: str = "",
    ville: str = "",
    max_results: int = 15,
    on_progress: Optional[ProgressCallback] = None,
) -> ScrapeResult:
    """Exécute un acteur Apify (Facebook / Instagram / TikTok) et nettoie les résultats."""
    token = (api_token or "").strip()
    if not token:
        return ScrapeResult(
            source=source_name,
            items=[],
            blocked=True,
            warning="Clé API Apify manquante. Renseignez votre clé dans Paramètres (⚙).",
        )

    actor_id = APIFY_ACTORS.get(source_name)
    if not actor_id:
        return ScrapeResult(
            source=source_name,
            items=[],
            warning=f"Source Apify inconnue : {source_name}",
        )

    gov_filter = "" if gouvernorat in ("", "Toute la Tunisie") else gouvernorat
    payload = _build_actor_input(source_name, keyword, gouvernorat, ville, max_results)

    try:
        if on_progress:
            on_progress(15, f"Lancement de {source_name} sur Apify...")

        start_resp = requests.post(
            f"{APIFY_BASE_URL}/acts/{actor_id}/runs",
            params={"token": token},
            json=payload,
            timeout=20,
        )

        if start_resp.status_code == 401:
            return ScrapeResult(
                source=source_name,
                items=[],
                blocked=True,
                warning="Clé API Apify invalide ou expirée. Vérifiez votre clé dans Paramètres.",
            )
        if start_resp.status_code in (402, 403):
            return ScrapeResult(
                source=source_name,
                items=[],
                blocked=True,
                warning="Crédits Apify insuffisants ou accès refusé pour cet acteur.",
            )
        if start_resp.status_code >= 400:
            return ScrapeResult(
                source=source_name,
                items=[],
                warning=f"Erreur Apify ({start_resp.status_code}) sur {source_name}.",
            )

        run_data = start_resp.json().get("data", {})
        run_id = run_data.get("id")
        dataset_id = run_data.get("defaultDatasetId")
        if not run_id or not dataset_id:
            return ScrapeResult(
                source=source_name,
                items=[],
                warning=f"Réponse Apify inattendue pour {source_name}.",
            )

        # Suit l'avancement du run Apify (jusqu'à 90s)
        status = run_data.get("status", "RUNNING")
        for step in range(45):
            if status in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
                break
            if on_progress:
                pct = min(85, 25 + step * 2)
                on_progress(pct, f"Collecte Apify en cours ({status})...")
            time.sleep(2)
            poll_resp = requests.get(
                f"{APIFY_BASE_URL}/actor-runs/{run_id}",
                params={"token": token},
                timeout=15,
            )
            if poll_resp.status_code == 200:
                status = poll_resp.json().get("data", {}).get("status", status)

        if status != "SUCCEEDED":
            return ScrapeResult(
                source=source_name,
                items=[],
                warning=f"La collecte {source_name} sur Apify s'est terminée avec le statut : {status}.",
            )

        if on_progress:
            on_progress(90, f"Téléchargement des résultats {source_name}...")

        ds_resp = requests.get(
            f"{APIFY_BASE_URL}/datasets/{dataset_id}/items",
            params={"token": token, "limit": max_results, "clean": "true"},
            timeout=20,
        )
        if ds_resp.status_code != 200:
            return ScrapeResult(
                source=source_name,
                items=[],
                warning=f"Impossible de lire le dataset Apify ({ds_resp.status_code}).",
            )

        raw_items = ds_resp.json()
        parsed_items: list[dict] = []
        for raw in raw_items:
            if len(parsed_items) >= max_results:
                break
            parsed = _parse_apify_item(source_name, raw, keyword, gov_filter, ville)
            if parsed:
                parsed_items.append(parsed)

        return ScrapeResult(source=source_name, items=parsed_items)

    except requests.Timeout:
        return ScrapeResult(
            source=source_name,
            items=[],
            warning=f"Délai d'attente dépassé lors de la communication avec Apify ({source_name}).",
        )
    except Exception as exc:
        return ScrapeResult(
            source=source_name,
            items=[],
            warning=f"Erreur de connexion Apify ({str(exc)[:90]}).",
        )
