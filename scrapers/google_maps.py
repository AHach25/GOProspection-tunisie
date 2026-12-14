"""Scraper Google Maps via Playwright (entreprises, ateliers, artisans, commerces en Tunisie)."""

import re
from typing import Optional
from urllib.parse import quote_plus

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from constants import detect_governorate, extract_tunisian_phones
from scrapers.base import ProgressCallback, ScrapeResult, polite_delay, random_user_agent


def _clean_icon_text(text: str) -> str:
    """Supprime les icônes Material/Unicode et espaces superflus."""
    if not text:
        return ""
    cleaned = re.sub(r"[\ue000-\uf8ff]", " ", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_place_panel(page, fallback_name: str, fallback_gov: str, fallback_ville: str, keyword: str, place_url: str) -> Optional[dict]:
    """Extrait les données d'une fiche Google Maps ouverte."""
    name = fallback_name
    try:
        h1 = page.locator("h1.DUwDvf").first
        h1.wait_for(state="visible", timeout=5000)
        txt_h1 = h1.inner_text().strip()
        if txt_h1:
            name = txt_h1
    except Exception:
        pass

    if not name:
        return None

    category = ""
    try:
        cat_btn = page.locator("button.DkEaL").first
        if cat_btn.count() and cat_btn.is_visible():
            category = cat_btn.inner_text().strip()
    except Exception:
        pass

    address = ""
    try:
        addr_btn = page.locator('button[data-item-id="address"]').first
        if addr_btn.count() and addr_btn.is_visible():
            address = _clean_icon_text(addr_btn.inner_text())
    except Exception:
        pass

    phone = ""
    try:
        phone_btn = page.locator('button[data-item-id^="phone:tel:"]').first
        if phone_btn.count():
            raw_p = phone_btn.get_attribute("data-item-id") or phone_btn.inner_text()
            phones = extract_tunisian_phones(raw_p)
            if phones:
                phone = phones[0]
    except Exception:
        pass

    if not phone:
        try:
            main_panel = page.locator('div[role="main"]').first.inner_text(timeout=2000)
            phones = extract_tunisian_phones(main_panel)
            if phones:
                phone = phones[0]
        except Exception:
            pass

    gov_detected = detect_governorate(f"{address} {name}", fallback=fallback_gov)
    ville_clean = address[:80] if address else fallback_ville

    return {
        "nom": name,
        "activite": category or keyword,
        "gouvernorat": gov_detected,
        "ville": ville_clean,
        "telephone": phone,
        "url_source": place_url,
    }


def scrape_google_maps(
    keyword: str,
    gouvernorat: str = "",
    ville: str = "",
    max_results: int = 15,
    on_progress: Optional[ProgressCallback] = None,
) -> ScrapeResult:
    """Recherche des fiches professionnelles sur Google Maps en Tunisie."""
    items: list[dict] = []
    gov_filter = "" if gouvernorat in ("", "Toute la Tunisie") else gouvernorat

    query_parts = [keyword]
    if ville:
        query_parts.append(ville)
    if gov_filter:
        query_parts.append(gov_filter)
    query_parts.append("Tunisie")
    search_query = " ".join(p for p in query_parts if p)

    maps_url = f"https://www.google.com/maps/search/{quote_plus(search_query)}?hl=fr"

    browser = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ],
            )
            context = browser.new_context(
                locale="fr-TN",
                viewport={"width": 1366, "height": 820},
                user_agent=random_user_agent(),
            )
            page = context.new_page()
            page.set_default_timeout(12000)

            if on_progress:
                on_progress(10, f"Ouverture de Google Maps pour « {search_query} »...")

            page.goto(maps_url, wait_until="domcontentloaded", timeout=25000)
            polite_delay(1.8, 2.6)

            # Gère l'éventuelle fenêtre de consentement Google
            for btn_text in ["Tout accepter", "Accept all", "J'accepte"]:
                try:
                    btn = page.locator(f"button:has-text('{btn_text}')").first
                    if btn.count() and btn.is_visible():
                        btn.click()
                        polite_delay(1.2, 1.8)
                        break
                except Exception:
                    pass

            # Vérifie si Google affiche un CAPTCHA / blocage anti-robot
            current_url = page.url.lower()
            body_text = ""
            try:
                body_text = page.locator("body").inner_text(timeout=3000).lower()
            except Exception:
                pass

            if "sorry/index" in current_url or "unusual traffic" in body_text or "trafic inhabituel" in body_text:
                return ScrapeResult(
                    source="Google Maps",
                    items=[],
                    blocked=True,
                    warning="Google Maps a temporairement bloqué les requêtes (vérification anti-robot). Réessayez plus tard.",
                )

            feed = page.locator('div[role="feed"]').first
            has_feed = False
            try:
                feed.wait_for(state="visible", timeout=7000)
                has_feed = True
            except PlaywrightTimeoutError:
                has_feed = False

            if has_feed:
                last_count = 0
                for scroll_try in range(8):
                    cards = page.locator('div[role="feed"] a.hfpxzc')
                    count = cards.count()
                    if count >= max_results:
                        break
                    if count == last_count and scroll_try >= 2:
                        break
                    last_count = count
                    try:
                        feed.evaluate("el => el.scrollBy(0, 1200)")
                    except Exception:
                        pass
                    polite_delay(0.9, 1.4)

                cards = page.locator('div[role="feed"] a.hfpxzc')
                places_to_visit: list[tuple[str, str]] = []
                seen_hrefs: set[str] = set()
                for idx in range(cards.count()):
                    if len(places_to_visit) >= max_results:
                        break
                    c = cards.nth(idx)
                    href = c.get_attribute("href") or ""
                    aria_name = (c.get_attribute("aria-label") or "").strip()
                    if href and href not in seen_hrefs:
                        seen_hrefs.add(href)
                        places_to_visit.append((aria_name, href))

                total_places = len(places_to_visit)
                seen_names: set[str] = set()

                for idx, (aria_name, href) in enumerate(places_to_visit):
                    if on_progress:
                        pct = 20 + int(((idx + 1) / max(1, total_places)) * 75)
                        on_progress(pct, f"Extraction fiche {idx + 1}/{total_places}...")

                    try:
                        page.goto(href, wait_until="domcontentloaded", timeout=20000)
                        polite_delay(0.8, 1.3)
                        item = _extract_place_panel(
                            page=page,
                            fallback_name=aria_name,
                            fallback_gov=gov_filter,
                            fallback_ville=ville,
                            keyword=keyword,
                            place_url=href,
                        )
                        if item and item["nom"] not in seen_names:
                            seen_names.add(item["nom"])
                            items.append(item)
                    except Exception:
                        continue
            else:
                item = _extract_place_panel(
                    page=page,
                    fallback_name="",
                    fallback_gov=gov_filter,
                    fallback_ville=ville,
                    keyword=keyword,
                    place_url=page.url,
                )
                if item:
                    items.append(item)

            context.close()
            browser.close()
            browser = None

    except Exception as exc:
        return ScrapeResult(
            source="Google Maps",
            items=items,
            warning=f"Google Maps est temporairement indisponible ou bloqué ({str(exc)[:100]}).",
        )
    finally:
        if browser:
            try:
                browser.close()
            except Exception:
                pass

    if not items:
        return ScrapeResult(
            source="Google Maps",
            items=[],
            warning="Google Maps n'a retourné aucune fiche exploitable pour cette recherche (ou limite temporaire).",
        )

    return ScrapeResult(source="Google Maps", items=items)
