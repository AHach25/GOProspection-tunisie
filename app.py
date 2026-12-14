"""Serveur web local FastAPI pour Advans GO - Prospection Tunisie."""

from io import BytesIO
import os
import threading
import uuid
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import BaseModel

from constants import (
    CATEGORIES_PROSPECTION,
    DEFAULT_WHATSAPP_TEMPLATE,
    GOUVERNORATS_TUNISIE,
    SOURCES_DISPONIBLES,
    STATUTS_PROSPECTION,
)
from database import (
    cleanup_unretained,
    delete_prospect,
    get_kpis_and_filters,
    get_setting,
    init_db,
    query_prospects,
    set_setting,
    update_prospect,
)
from scrapers.manager import run_scraping_job

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

app = FastAPI(title="Advans GO - Prospection Tunisie", version="1.0.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# État en mémoire des tâches de collecte en cours
SCRAPE_JOBS: dict[str, dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()


@app.on_event("startup")
def on_startup() -> None:
    init_db()


class ScrapeRequest(BaseModel):
    keyword: str
    gouvernorat: str = "Toute la Tunisie"
    ville: str = ""
    max_results: int = 15
    sources: list[str]


class ProspectUpdateRequest(BaseModel):
    statut: Optional[str] = None
    note: Optional[str] = None
    favori: Optional[bool] = None
    date_rappel: Optional[str] = None


class CleanupRequest(BaseModel):
    scope: str = "all"


class SettingsUpdateRequest(BaseModel):
    whatsapp_template: Optional[str] = None
    apify_api_token: Optional[str] = None


def _mask_token(tok: str) -> str:
    tok = (tok or "").strip()
    if len(tok) <= 8:
        return "••••••••" if tok else ""
    return f"{tok[:6]}••••{tok[-4:]}"


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/api/meta")
def get_meta() -> dict[str, Any]:
    apify_tok = get_setting("apify_api_token", "")
    return {
        "gouvernorats": GOUVERNORATS_TUNISIE,
        "statuts": STATUTS_PROSPECTION,
        "categories": CATEGORIES_PROSPECTION,
        "sources": SOURCES_DISPONIBLES,
        "default_whatsapp_template": DEFAULT_WHATSAPP_TEMPLATE,
        "whatsapp_template": get_setting("whatsapp_template", DEFAULT_WHATSAPP_TEMPLATE),
        "apify_configured": bool(apify_tok.strip()),
        "apify_token_masked": _mask_token(apify_tok),
    }


@app.get("/api/settings")
def read_settings() -> dict[str, Any]:
    apify_tok = get_setting("apify_api_token", "")
    return {
        "whatsapp_template": get_setting("whatsapp_template", DEFAULT_WHATSAPP_TEMPLATE),
        "default_whatsapp_template": DEFAULT_WHATSAPP_TEMPLATE,
        "apify_configured": bool(apify_tok.strip()),
        "apify_token_masked": _mask_token(apify_tok),
    }


@app.put("/api/settings")
def save_settings(payload: SettingsUpdateRequest) -> dict[str, Any]:
    if payload.whatsapp_template is not None:
        tpl = payload.whatsapp_template.strip() or DEFAULT_WHATSAPP_TEMPLATE
        set_setting("whatsapp_template", tpl)

    if payload.apify_api_token is not None:
        set_setting("apify_api_token", payload.apify_api_token.strip())

    apify_tok = get_setting("apify_api_token", "")
    return {
        "whatsapp_template": get_setting("whatsapp_template", DEFAULT_WHATSAPP_TEMPLATE),
        "apify_configured": bool(apify_tok.strip()),
        "apify_token_masked": _mask_token(apify_tok),
    }


@app.post("/api/scrape")
def start_scrape(payload: ScrapeRequest) -> dict[str, str]:
    keyword = payload.keyword.strip()
    if not keyword:
        raise HTTPException(status_code=400, detail="Le mot-clé ou l'activité est obligatoire.")
    if not payload.sources:
        raise HTTPException(status_code=400, detail="Veuillez sélectionner au moins une source.")

    max_res = max(1, min(100, payload.max_results))
    job_id = str(uuid.uuid4())

    with JOBS_LOCK:
        SCRAPE_JOBS[job_id] = {
            "job_id": job_id,
            "status": "running",
            "progress": 2,
            "message": "Initialisation du moteur de collecte...",
            "found_count": 0,
            "new_count": 0,
            "duplicates_count": 0,
            "warnings": [],
            "logs": [f"Démarrage : « {keyword} » ({payload.gouvernorat or 'Toute la Tunisie'})"],
        }

    def worker() -> None:
        def update_cb(state: dict[str, Any]) -> None:
            with JOBS_LOCK:
                if job_id in SCRAPE_JOBS:
                    SCRAPE_JOBS[job_id].update(state)

        try:
            result = run_scraping_job(
                keyword=keyword,
                gouvernorat=payload.gouvernorat,
                ville=payload.ville,
                max_results=max_res,
                sources=payload.sources,
                on_progress=update_cb,
            )
            with JOBS_LOCK:
                SCRAPE_JOBS[job_id].update(result)
                SCRAPE_JOBS[job_id]["status"] = "completed"
        except Exception as exc:
            with JOBS_LOCK:
                SCRAPE_JOBS[job_id].update(
                    {
                        "status": "error",
                        "progress": 100,
                        "message": f"Une erreur est survenue : {exc}",
                    }
                )

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    return {"job_id": job_id}


@app.get("/api/scrape/{job_id}")
def get_scrape_status(job_id: str) -> dict[str, Any]:
    with JOBS_LOCK:
        job = SCRAPE_JOBS.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Tâche de collecte introuvable.")
        return dict(job)


@app.get("/api/prospects")
def list_prospects(
    gouvernorat: str = Query(default=""),
    categorie: str = Query(default=""),
    activite: str = Query(default=""),
    source: str = Query(default=""),
    statut: str = Query(default=""),
    search: str = Query(default=""),
    view: str = Query(default="latest"),
    rappel: str = Query(default=""),
) -> dict[str, Any]:
    items = query_prospects(
        gouvernorat=gouvernorat,
        categorie=categorie,
        activite=activite,
        source=source,
        statut=statut,
        search=search,
        view=view,
        rappel=rappel,
    )
    meta = get_kpis_and_filters()
    return {
        "items": items,
        "count": len(items),
        "kpis": meta["kpis"],
        "filters": meta["filters"],
    }


@app.post("/api/prospects/cleanup")
def cleanup_prospects(payload: CleanupRequest) -> dict[str, Any]:
    deleted_count = cleanup_unretained(scope=payload.scope)
    meta = get_kpis_and_filters()
    return {"deleted_count": deleted_count, "kpis": meta["kpis"]}


@app.patch("/api/prospects/{prospect_id}")
def patch_prospect(prospect_id: int, payload: ProspectUpdateRequest) -> dict[str, Any]:
    try:
        updated = update_prospect(
            prospect_id,
            statut=payload.statut,
            note=payload.note,
            favori=payload.favori,
            date_rappel=payload.date_rappel,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if not updated:
        raise HTTPException(status_code=404, detail="Prospect introuvable.")

    meta = get_kpis_and_filters()
    return {"item": updated, "kpis": meta["kpis"]}


@app.delete("/api/prospects/{prospect_id}")
def remove_prospect(prospect_id: int) -> dict[str, Any]:
    ok = delete_prospect(prospect_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Prospect introuvable.")
    meta = get_kpis_and_filters()
    return {"deleted": True, "kpis": meta["kpis"]}


@app.get("/api/export")
def export_excel(
    gouvernorat: str = Query(default=""),
    categorie: str = Query(default=""),
    activite: str = Query(default=""),
    source: str = Query(default=""),
    statut: str = Query(default=""),
    search: str = Query(default=""),
    view: str = Query(default="favorites"),
    rappel: str = Query(default=""),
) -> StreamingResponse:
    items = query_prospects(
        gouvernorat=gouvernorat,
        categorie=categorie,
        activite=activite,
        source=source,
        statut=statut,
        search=search,
        view=view,
        rappel=rappel,
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Prospects Tunisie"

    headers = [
        "ID",
        "Nom / Titre",
        "Catégorie",
        "Activité / Mot-clé",
        "Gouvernorat",
        "Ville / Délégation",
        "Téléphone",
        "Source",
        "Lien Source",
        "Date d'ajout",
        "Date de rappel",
        "Statut",
        "Note de suivi",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="008237", end_color="008237", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row_data in items:
        ws.append(
            [
                row_data["id"],
                row_data["nom"],
                row_data["categorie"],
                row_data["activite"] or row_data["mot_cle"],
                row_data["gouvernorat"],
                row_data["ville"],
                row_data["telephone"],
                row_data["source"],
                row_data["url_source"],
                row_data["date_ajout"],
                row_data.get("date_rappel", ""),
                row_data["statut"],
                row_data["note"],
            ]
        )

    col_widths = [8, 34, 20, 26, 16, 20, 16, 18, 42, 18, 15, 16, 36]
    for idx, width in enumerate(col_widths, start=1):
        col_letter = ws.cell(row=1, column=idx).column_letter
        ws.column_dimensions[col_letter].width = width

    ws.freeze_panes = "A2"

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)

    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="prospects_tunisie.xlsx"'
        },
    )
