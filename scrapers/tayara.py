"""Scraper pour Tayara.tn (petites annonces en Tunisie - secteur informel, services, agriculture)."""

import json
import re
from typing import Optional
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from constants import detect_governorate, extract_tunisian_phones, normalize_text
from scrapers.base import ProgressCallback, ScrapeResult, create_http_session, polite_delay


def _extract_next_data(html: str) -> Optional[dict]:
    soup = BeautifulSoup(html, "lxml")
    script = soup.find("script", id="__NEXT_DATA__")
    if not script or not script.string:
        return None
    try:
        return json.loads(script.string)
    except json.JSONDecodeError:
        return None


def scrape_tayara(
    keyword: str,
    gouvernorat: str = "",
    ville: str = "",
    max_results: int = 15,
    on_progress: Optional[ProgressCallback] = None,
) -> ScrapeResult:
    """Collecte des prospects sur Tayara.tn à partir du mot-clé et de la zone."""
    session = create_http_session()
    items: list[dict] = []
    seen_ids: set[str] = set()

    gov_filter = "" if gouvernorat in ("", "Toute la Tunisie") else gouvernorat
    gov_norm = normalize_text(gov_filter)
    ville_norm = normalize_text(ville)

    # Construit les requêtes (avec ville/gouvernorat si utile, puis mot-clé seul en complément)
    queries = []
    if ville:
        queries.append(f"{keyword} {ville}")
    if gov_filter and not ville:
        queries.append(f"{keyword} {gov_filter}")
    queries.append(keyword)

    max_pages = 3
    try:
        for q_idx, query in enumerate(queries):
            if len(items) >= max_results:
                break

            for page in range(1, max_pages + 1):
                if len(items) >= max_results:
                    break

                if on_progress:
                    pct = min(90, 10 + int((len(items) / max(1, max_results)) * 80))
                    on_progress(pct, f"Analyse de Tayara.tn (requête « {query} », page {page})...")

                url = f"https://www.tayara.tn/listing/?q={quote_plus(query)}&page={page}"
                resp = session.get(url, timeout=15)

                if resp.status_code in (403, 429, 503):
                    return ScrapeResult(
                        source="Tayara.tn",
                        items=items,
                        blocked=True,
                        warning="Tayara.tn bloque ou limite temporairement les requêtes automatisées. Réessayez un peu plus tard.",
                    )
                if resp.status_code != 200:
                    break

                soup = BeautifulSoup(resp.text, "lxml")
                # Récupère la correspondance id -> lien complet d'annonce
                id_to_href: dict[str, str] = {}
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    if "/item/" in href:
                        parts = [p for p in href.split("/") if p]
                        if parts:
                            id_to_href[parts[-1]] = href

                data = _extract_next_data(resp.text)
                if not data:
                    break

                sla = data.get("props", {}).get("pageProps", {}).get("searchedListingsAction", {})
                hits = sla.get("newHits") or sla.get("hits") or []
                if not hits:
                    break

                for hit in hits:
                    if len(items) >= max_results:
                        break
                    ad_id = str(hit.get("id") or "").strip()
                    if not ad_id or ad_id in seen_ids:
                        continue
                    seen_ids.add(ad_id)

                    loc = hit.get("location") or {}
                    ad_gov = (loc.get("governorate") or "").strip()
                    ad_del = (loc.get("delegation") or "").strip()

                    # Filtre géographique souple si un gouvernorat précis a été demandé
                    if gov_norm and ad_gov:
                        if gov_norm not in normalize_text(ad_gov) and normalize_text(ad_gov) not in gov_norm:
                            continue
                    if ville_norm and ad_del:
                        if ville_norm not in normalize_text(ad_del) and normalize_text(ad_del) not in ville_norm:
                            # Ne rejette pas si le titre ou la description mentionne la ville
                            text_blob = normalize_text(f"{hit.get('title', '')} {hit.get('description', '')}")
                            if ville_norm not in text_blob:
                                continue

                    title = (hit.get("title") or "").strip()
                    description = (hit.get("description") or "").strip()
                    href = id_to_href.get(ad_id)
                    item_url = (
                        f"https://www.tayara.tn{href}"
                        if href
                        else f"https://www.tayara.tn/item/ad/tn/tn/annonce/{ad_id}/"
                    )

                    # Récupère les détails complets (téléphone + nom vendeur)
                    fullname = ""
                    phone = ""
                    try:
                        polite_delay(0.35, 0.75)
                        d_resp = session.get(item_url, timeout=12)
                        if d_resp.status_code == 200:
                            d_json = _extract_next_data(d_resp.text)
                            if d_json:
                                pp = d_json.get("props", {}).get("pageProps", {})
                                ad_det = pp.get("adDetails") or {}
                                user_det = pp.get("adUserData") or {}
                                fullname = (user_det.get("fullname") or "").strip()
                                phone = (
                                    user_det.get("phonenumber")
                                    or ad_det.get("phone")
                                    or ""
                                )
                                if not ad_gov:
                                    ad_gov = (ad_det.get("location") or {}).get("governorate", "")
                                if not ad_del:
                                    ad_del = (ad_det.get("location") or {}).get("delegation", "")
                    except Exception:
                        pass

                    if not phone:
                        phones_in_desc = extract_tunisian_phones(description)
                        phone = phones_in_desc[0] if phones_in_desc else ""

                    # Formate un nom lisible
                    if fullname and fullname.lower() not in ("anonyme", "utilisateur", "user"):
                        display_name = f"{fullname} — {title[:55]}" if title else fullname
                    else:
                        display_name = title or "Annonceur Tayara"

                    items.append(
                        {
                            "nom": re.sub(r"\s+", " ", display_name).strip(),
                            "activite": title or keyword,
                            "gouvernorat": detect_governorate(ad_gov, fallback=gov_filter),
                            "ville": ad_del,
                            "telephone": phone,
                            "url_source": item_url,
                        }
                    )

                # Évite les requêtes inutiles si la première requête avec lieu n'a rien donné, passe au fallback
                if q_idx == 0 and len(queries) > 1 and len(items) >= max_results:
                    break

    except Exception as exc:
        return ScrapeResult(
            source="Tayara.tn",
            items=items,
            warning=f"Connexion interrompue avec Tayara.tn ({str(exc)[:90]}).",
        )

    return ScrapeResult(source="Tayara.tn", items=items)
