"""Orchestrateur des scrapers : exécute les sources choisies (Web + Apify), nettoie et enregistre."""

from datetime import datetime
from typing import Any, Callable
from constants import classify_category, detect_governorate, format_single_phone
from database import get_setting, insert_prospect_if_new
from scrapers.affare import scrape_affare
from scrapers.apify_social import APIFY_ACTORS, scrape_apify_source
from scrapers.google_maps import scrape_google_maps
from scrapers.pages_jaunes import scrape_pages_jaunes
from scrapers.tayara import scrape_tayara
from scrapers.tunisie_annonce import scrape_tunisie_annonce


def run_scraping_job(
    keyword: str,
    gouvernorat: str,
    ville: str,
    max_results: int,
    sources: list[str],
    on_progress: Callable[[dict[str, Any]], None],
    apify_token: str = "",
) -> dict[str, Any]:
    """
    Exécute séquentiellement les sources sélectionnées (Web et/ou Apify)
    et enregistre les prospects uniques dans SQLite.
    """
    keyword = (keyword or "").strip()
    gouvernorat = (gouvernorat or "").strip()
    ville = (ville or "").strip()
    batch_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{keyword[:20]}"

    if not keyword:
        raise ValueError("Veuillez saisir un mot-clé ou une activité.")
    if not sources:
        raise ValueError("Veuillez sélectionner au moins une source.")

    web_scraper_map = {
        "Google Maps": scrape_google_maps,
        "Tayara.tn": scrape_tayara,
        "Tunisie-Annonce.com": scrape_tunisie_annonce,
        "Pages Jaunes": scrape_pages_jaunes,
        "Affare.tn": scrape_affare,
    }

    selected = [s for s in sources if s in web_scraper_map or s in APIFY_ACTORS]
    if not selected:
        raise ValueError("Aucune source valide sélectionnée.")

    token = (apify_token or get_setting("apify_api_token", "")).strip()

    total_sources = len(selected)
    total_found = 0
    total_new = 0
    total_duplicates = 0
    warnings: list[str] = []
    logs: list[str] = []

    per_source_limit = max(3, (max_results + total_sources - 1) // total_sources)
    if total_sources == 1:
        per_source_limit = max_results

    for idx, source_name in enumerate(selected):
        base_pct = int((idx / total_sources) * 90)
        end_pct = int(((idx + 1) / total_sources) * 90)

        msg = f"Recherche sur {source_name} pour « {keyword} »..."
        logs.append(msg)
        on_progress(
            {
                "progress": max(5, base_pct),
                "message": msg,
                "found_count": total_found,
                "new_count": total_new,
                "duplicates_count": total_duplicates,
                "warnings": list(warnings),
                "logs": list(logs),
            }
        )

        def source_progress(local_pct: int, local_msg: str) -> None:
            scaled = base_pct + int((local_pct / 100.0) * max(1, end_pct - base_pct))
            on_progress(
                {
                    "progress": min(95, max(5, scaled)),
                    "message": f"[{source_name}] {local_msg}",
                    "found_count": total_found,
                    "new_count": total_new,
                    "duplicates_count": total_duplicates,
                    "warnings": list(warnings),
                    "logs": list(logs),
                }
            )

        remaining_needed = max(1, max_results - total_new)
        limit_for_this = min(per_source_limit, remaining_needed) if total_new < max_results else 0
        if limit_for_this <= 0:
            break

        try:
            if source_name in APIFY_ACTORS:
                res = scrape_apify_source(
                    source_name=source_name,
                    api_token=token,
                    keyword=keyword,
                    gouvernorat=gouvernorat,
                    ville=ville,
                    max_results=limit_for_this,
                    on_progress=source_progress,
                )
            else:
                res = web_scraper_map[source_name](
                    keyword=keyword,
                    gouvernorat=gouvernorat,
                    ville=ville,
                    max_results=limit_for_this,
                    on_progress=source_progress,
                )

            if res.warning:
                warnings.append(f"{source_name} : {res.warning}")
                logs.append(f"⚠️ {source_name} : {res.warning}")

            added_here = 0
            dup_here = 0
            for raw in res.items:
                if total_new >= max_results:
                    break
                nom = (raw.get("nom") or "").strip()
                if not nom:
                    continue

                raw_act = (raw.get("activite") or keyword).strip()
                raw_loc_text = f"{raw.get('ville', '')} {raw.get('gouvernorat', '')} {nom} {raw_act}"
                wanted_gov = "" if gouvernorat in ("", "Toute la Tunisie") else gouvernorat
                gov_detected_strict = detect_governorate(raw_loc_text, fallback="")
                if wanted_gov and gov_detected_strict and gov_detected_strict != "Non précisé" and gov_detected_strict != wanted_gov:
                    continue
                gov_clean = gov_detected_strict if gov_detected_strict not in ("", "Non précisé") else (wanted_gov or "Non précisé")
                ville_clean = (raw.get("ville") or ville or "").strip()
                phone_clean = format_single_phone(raw.get("telephone") or "")
                cat_clean = classify_category(keyword, nom, raw_act)

                prospect_payload = {
                    "nom": nom[:160],
                    "activite": raw_act[:160],
                    "categorie": cat_clean,
                    "mot_cle": keyword,
                    "gouvernorat": gov_clean,
                    "ville": ville_clean[:100],
                    "telephone": phone_clean,
                    "source": source_name,
                    "url_source": (raw.get("url_source") or "")[:500],
                    "search_batch": batch_id,
                }
                total_found += 1
                inserted, _ = insert_prospect_if_new(prospect_payload)
                if inserted:
                    total_new += 1
                    added_here += 1
                else:
                    total_duplicates += 1
                    dup_here += 1

            logs.append(
                f"✓ {source_name} : {len(res.items)} élément(s) analysé(s), {added_here} nouveau(x) ajouté(s), {dup_here} doublon(s) ignoré(s)."
            )

        except Exception as exc:
            warn = f"Erreur temporaire ou blocage sur {source_name} ({str(exc)[:120]})."
            warnings.append(warn)
            logs.append(f"⚠️ {warn}")

        on_progress(
            {
                "progress": end_pct,
                "message": f"{source_name} terminé ({total_new} nouveau(x) prospect(s)).",
                "found_count": total_found,
                "new_count": total_new,
                "duplicates_count": total_duplicates,
                "warnings": list(warnings),
                "logs": list(logs),
            }
        )

    final_msg = (
        f"Collecte terminée : {total_new} nouveau(x) prospect(s) ajouté(s) "
        f"({total_duplicates} doublon(s) ignoré(s))."
    )
    logs.append(final_msg)
    return {
        "progress": 100,
        "status": "completed",
        "message": final_msg,
        "found_count": total_found,
        "new_count": total_new,
        "duplicates_count": total_duplicates,
        "warnings": warnings,
        "logs": logs,
    }
