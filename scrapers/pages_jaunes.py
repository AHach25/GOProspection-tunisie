"""Scraper pour Pages Jaunes Tunisie (pagesjaunes.com.tn) avec gestion anti-timeout."""

import re
from typing import Optional
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup
from ddgs import DDGS
import requests

from constants import detect_governorate, extract_tunisian_phones
from scrapers.base import ProgressCallback, ScrapeResult, create_http_session


def _search_via_index(keyword: str, location: str, max_results: int) -> list[dict]:
    """Repli via moteur de recherche si pagesjaunes.com.tn est temporairement inaccessible."""
    items: list[dict] = []
    q = f'site:pagesjaunes.com.tn "{keyword}"'
    if location:
        q += f' "{location}"'

    for backend in ("bing", "yahoo", "ecosia"):
        try:
            with DDGS() as ddgs:
                results = list(ddgs.text(q, backend=backend, max_results=max_results))
            for r in results:
                href = (r.get("href") or "").strip()
                if not href.startswith("http"):
                    continue
                title = (r.get("title") or "").split("|")[0].split("- Pages")[0].strip()
                body = (r.get("body") or "").strip()
                phones = extract_tunisian_phones(f"{title} {body}")
                if not title:
                    continue
                items.append(
                    {
                        "nom": title[:140],
                        "activite": keyword,
                        "gouvernorat": detect_governorate(f"{title} {body}", fallback=location),
                        "ville": location,
                        "telephone": phones[0] if phones else "",
                        "url_source": href,
                    }
                )
            if items:
                break
        except Exception:
            continue
    return items[:max_results]


def scrape_pages_jaunes(
    keyword: str,
    gouvernorat: str = "",
    ville: str = "",
    max_results: int = 15,
    on_progress: Optional[ProgressCallback] = None,
) -> ScrapeResult:
    """Collecte des entreprises depuis Pages Jaunes Tunisie (pagesjaunes.com.tn)."""
    session = create_http_session()
    items: list[dict] = []
    seen_urls: set[str] = set()

    gov_filter = "" if gouvernorat in ("", "Toute la Tunisie") else gouvernorat
    location = ville or gov_filter or "Tunisie"

    candidate_urls = [
        f"https://www.pagesjaunes.com.tn/recherche?q={quote_plus(keyword)}&where={quote_plus(location)}",
        f"https://www.pagesjaunes.com.tn/search?what={quote_plus(keyword)}&where={quote_plus(location)}",
    ]

    timed_out_or_blocked = False
    last_error = ""

    for idx, url in enumerate(candidate_urls):
        if len(items) >= max_results:
            break
        if on_progress:
            on_progress(15 + idx * 30, f"Connexion à Pages Jaunes Tunisie ({location})...")

        try:
            resp = session.get(url, timeout=10)
            if resp.status_code in (403, 429, 502, 503, 520, 522, 524):
                timed_out_or_blocked = True
                last_error = f"HTTP {resp.status_code}"
                continue
            if resp.status_code != 200:
                continue

            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.select(
                ".company-item, .listing-item, .result-item, article, .card, .pj-item"
            )
            if not cards:
                # Fallback générique sur les liens de fiches
                cards = [
                    a.parent
                    for a in soup.find_all("a", href=True)
                    if any(k in a["href"] for k in ("/entreprise/", "/pro/", "/fiche/"))
                ]

            for card in cards:
                if len(items) >= max_results:
                    break
                text_block = card.get_text(" ", strip=True)
                if len(text_block) < 10:
                    continue

                a_tag = card.find("a", href=True)
                link = urljoin("https://www.pagesjaunes.com.tn/", a_tag["href"]) if a_tag else url
                if link in seen_urls:
                    continue

                h_tag = card.find(["h2", "h3", "h4"]) or a_tag
                nom = h_tag.get_text(" ", strip=True) if h_tag else ""
                if not nom or len(nom) < 2:
                    continue

                phones = extract_tunisian_phones(text_block)
                if not phones and not a_tag:
                    continue

                seen_urls.add(link)
                items.append(
                    {
                        "nom": re.sub(r"\s+", " ", nom)[:140],
                        "activite": keyword,
                        "gouvernorat": detect_governorate(text_block, fallback=gov_filter),
                        "ville": ville or location,
                        "telephone": phones[0] if phones else "",
                        "url_source": link,
                    }
                )

            if items:
                break
        except (requests.Timeout, requests.ConnectionError) as exc:
            timed_out_or_blocked = True
            last_error = str(exc)[:80]
        except Exception as exc:
            last_error = str(exc)[:80]

    # Repli via moteur de recherche si le site direct est lent/inaccessible
    if not items:
        if on_progress:
            on_progress(75, "Pages Jaunes direct lent/indisponible — vérification via index Web...")
        items = _search_via_index(keyword, "" if location == "Tunisie" else location, max_results)

    if not items and (timed_out_or_blocked or last_error):
        return ScrapeResult(
            source="Pages Jaunes",
            items=[],
            blocked=True,
            warning="Pages Jaunes Tunisie (pagesjaunes.com.tn) est actuellement très lent ou temporairement inaccessible. Les autres sources continuent normalement.",
        )

    return ScrapeResult(source="Pages Jaunes", items=items)
