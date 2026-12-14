"""Gestion de la base de données SQLite locale pour Advans Tunisie Prospection."""

import os
import sqlite3
from datetime import datetime
from typing import Any, Optional

from constants import (
    DEFAULT_WHATSAPP_TEMPLATE,
    STATUTS_PROSPECTION,
    classify_category,
    format_single_phone,
    geolocate_prospect,
    normalize_text,
    phone_digits_only,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "prospects.db")


def get_connection() -> sqlite3.Connection:
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialise la table prospects, les index et migre les colonnes si besoin."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS prospects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nom TEXT NOT NULL,
                activite TEXT DEFAULT '',
                categorie TEXT DEFAULT 'Services',
                mot_cle TEXT DEFAULT '',
                gouvernorat TEXT DEFAULT '',
                ville TEXT DEFAULT '',
                telephone TEXT DEFAULT '',
                telephone_digits TEXT DEFAULT '',
                dedup_key TEXT DEFAULT '',
                source TEXT NOT NULL,
                url_source TEXT DEFAULT '',
                statut TEXT DEFAULT 'Nouveau',
                note TEXT DEFAULT '',
                date_ajout TEXT NOT NULL,
                favori INTEGER DEFAULT 0,
                search_batch TEXT DEFAULT '',
                date_rappel TEXT DEFAULT ''
            )
            """
        )

        # Migration douce pour les bases déjà existantes
        cols = {
            r["name"]
            for r in conn.execute("PRAGMA table_info(prospects)").fetchall()
        }
        if "favori" not in cols:
            conn.execute("ALTER TABLE prospects ADD COLUMN favori INTEGER DEFAULT 0")
        if "search_batch" not in cols:
            conn.execute("ALTER TABLE prospects ADD COLUMN search_batch TEXT DEFAULT ''")
        if "date_rappel" not in cols:
            conn.execute("ALTER TABLE prospects ADD COLUMN date_rappel TEXT DEFAULT ''")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('whatsapp_template', ?)",
            (DEFAULT_WHATSAPP_TEMPLATE,),
        )
        conn.execute(
            "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('apify_api_token', '')",
        )

        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_telephone_digits ON prospects(telephone_digits)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_dedup_key ON prospects(dedup_key)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_statut ON prospects(statut)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_batch ON prospects(search_batch)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_rappel ON prospects(date_rappel)"
        )
        conn.commit()


def build_dedup_key(nom: str, gouvernorat: str, ville: str) -> str:
    """Clé normalisée basée sur nom + ville/gouvernorat."""
    n_nom = normalize_text(nom)
    loc = normalize_text(ville) or normalize_text(gouvernorat)
    return f"{n_nom}|{loc}"


def insert_prospect_if_new(item: dict[str, Any]) -> tuple[bool, Optional[int]]:
    """
    Insère un prospect uniquement s'il n'est pas déjà en base.
    Déduplication sur :
      1. Numéro de téléphone (8 chiffres) s'il est renseigné
      2. Sinon, nom + ville/gouvernorat exacts normalisés
    Retourne (True, id) si inséré, (False, None) si doublon.
    """
    nom = (item.get("nom") or "").strip()
    if not nom:
        return False, None

    activite = (item.get("activite") or "").strip()
    mot_cle = (item.get("mot_cle") or "").strip()
    gouvernorat = (item.get("gouvernorat") or "").strip()
    ville = (item.get("ville") or "").strip()
    raw_phone = item.get("telephone") or ""
    phone_fmt = format_single_phone(raw_phone)
    phone_digits = phone_digits_only(phone_fmt or raw_phone)

    categorie = item.get("categorie") or classify_category(mot_cle, nom, activite)
    source = (item.get("source") or "Web").strip()
    url_source = (item.get("url_source") or "").strip()
    dedup_key = build_dedup_key(nom, gouvernorat, ville)
    date_ajout = datetime.now().strftime("%Y-%m-%d %H:%M")
    search_batch = (item.get("search_batch") or "").strip()

    with get_connection() as conn:
        if phone_digits:
            row = conn.execute(
                "SELECT id FROM prospects WHERE telephone_digits = ? LIMIT 1",
                (phone_digits,),
            ).fetchone()
            if row:
                return False, None

        row = conn.execute(
            "SELECT id FROM prospects WHERE dedup_key = ? LIMIT 1",
            (dedup_key,),
        ).fetchone()
        if row:
            return False, None

        cursor = conn.execute(
            """
            INSERT INTO prospects (
                nom, activite, categorie, mot_cle, gouvernorat, ville,
                telephone, telephone_digits, dedup_key, source, url_source,
                statut, note, date_ajout, favori, search_batch
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Nouveau', '', ?, 0, ?)
            """,
            (
                nom,
                activite,
                categorie,
                mot_cle,
                gouvernorat,
                ville,
                phone_fmt,
                phone_digits,
                dedup_key,
                source,
                url_source,
                date_ajout,
                search_batch,
            ),
        )
        conn.commit()
        return True, cursor.lastrowid


def get_latest_batch(conn: sqlite3.Connection) -> str:
    """Retourne l'identifiant du lot de recherche le plus récent."""
    row = conn.execute(
        "SELECT search_batch FROM prospects WHERE search_batch != '' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return row["search_batch"] if row else ""


def query_prospects(
    gouvernorat: str = "",
    categorie: str = "",
    activite: str = "",
    source: str = "",
    statut: str = "",
    search: str = "",
    view: str = "all",
    rappel: str = "",
) -> list[dict[str, Any]]:
    """
    Retourne les prospects filtrés selon la vue et les alertes de relance.
    """
    clauses = ["1=1"]
    params: list[Any] = []
    today_str = datetime.now().strftime("%Y-%m-%d")

    with get_connection() as conn:
        if view == "latest":
            latest = get_latest_batch(conn)
            if latest:
                clauses.append("search_batch = ?")
                params.append(latest)
            else:
                clauses.append("statut = 'Nouveau'")
        elif view == "favorites":
            clauses.append("favori = 1")

        if rappel == "today":
            clauses.append("date_rappel = ? AND statut != 'Non intéressé'")
            params.append(today_str)
        elif rappel == "overdue":
            clauses.append("date_rappel != '' AND date_rappel < ? AND statut != 'Non intéressé'")
            params.append(today_str)

        if gouvernorat:
            clauses.append("gouvernorat = ?")
            params.append(gouvernorat)
        if categorie:
            clauses.append("categorie = ?")
            params.append(categorie)
        if activite:
            clauses.append("(LOWER(activite) LIKE ? OR LOWER(mot_cle) LIKE ?)")
            like_act = f"%{activite.lower().strip()}%"
            params.extend([like_act, like_act])
        if source:
            clauses.append("source = ?")
            params.append(source)
        if statut:
            clauses.append("statut = ?")
            params.append(statut)
        if search:
            s = f"%{search.lower().strip()}%"
            clauses.append(
                "("
                "LOWER(nom) LIKE ? OR "
                "LOWER(activite) LIKE ? OR "
                "LOWER(mot_cle) LIKE ? OR "
                "LOWER(ville) LIKE ? OR "
                "LOWER(gouvernorat) LIKE ? OR "
                "telephone LIKE ? OR "
                "LOWER(note) LIKE ?"
                ")"
            )
            params.extend([s, s, s, s, s, s, s])

        sql = f"""
            SELECT id, nom, activite, categorie, mot_cle, gouvernorat, ville,
                   telephone, telephone_digits, source, url_source, statut,
                   note, date_ajout, favori, search_batch, date_rappel
            FROM prospects
            WHERE {' AND '.join(clauses)}
            ORDER BY id DESC
        """
        rows = conn.execute(sql, params).fetchall()
        results = []
        for r in rows:
            item = dict(r)
            geo = geolocate_prospect(
                url_source=item.get("url_source", ""),
                gouvernorat=item.get("gouvernorat", ""),
                ville=item.get("ville", ""),
                prospect_id=item["id"],
            )
            item["lat"] = geo["lat"]
            item["lng"] = geo["lng"]
            item["exact_geo"] = geo["exact"]
            results.append(item)
        return results


def get_kpis_and_filters() -> dict[str, Any]:
    """Retourne les compteurs KPI globaux, les compteurs des vues et les alertes de relance."""
    today_str = datetime.now().strftime("%Y-%m-%d")
    with get_connection() as conn:
        kpi_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN statut = 'Nouveau' THEN 1 ELSE 0 END) AS nouveaux,
                SUM(CASE WHEN statut = 'À appeler' THEN 1 ELSE 0 END) AS a_appeler,
                SUM(CASE WHEN statut = 'Contacté' THEN 1 ELSE 0 END) AS contactes,
                SUM(CASE WHEN statut = 'Intéressé' THEN 1 ELSE 0 END) AS interesses,
                SUM(CASE WHEN favori = 1 THEN 1 ELSE 0 END) AS favoris,
                SUM(CASE WHEN favori = 0 AND statut IN ('Nouveau', 'Non intéressé') THEN 1 ELSE 0 END) AS cleanable,
                SUM(CASE WHEN date_rappel = ? AND statut != 'Non intéressé' THEN 1 ELSE 0 END) AS rappels_aujourdhui,
                SUM(CASE WHEN date_rappel != '' AND date_rappel < ? AND statut != 'Non intéressé' THEN 1 ELSE 0 END) AS rappels_en_retard
            FROM prospects
            """,
            (today_str, today_str),
        ).fetchone()

        latest = get_latest_batch(conn)
        if latest:
            latest_count = conn.execute(
                "SELECT COUNT(*) FROM prospects WHERE search_batch = ?",
                (latest,),
            ).fetchone()[0]
        else:
            latest_count = kpi_row["nouveaux"] or 0

        govs = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT gouvernorat FROM prospects WHERE gouvernorat != '' ORDER BY gouvernorat"
            ).fetchall()
        ]
        sources = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT source FROM prospects WHERE source != '' ORDER BY source"
            ).fetchall()
        ]
        categories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT categorie FROM prospects WHERE categorie != '' ORDER BY categorie"
            ).fetchall()
        ]
        mots_cles = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT mot_cle FROM prospects WHERE mot_cle != '' ORDER BY mot_cle"
            ).fetchall()
        ]

    return {
        "kpis": {
            "total": kpi_row["total"] or 0,
            "nouveaux": kpi_row["nouveaux"] or 0,
            "a_appeler": kpi_row["a_appeler"] or 0,
            "contactes": kpi_row["contactes"] or 0,
            "interesses": kpi_row["interesses"] or 0,
            "favoris": kpi_row["favoris"] or 0,
            "cleanable": kpi_row["cleanable"] or 0,
            "latest": latest_count or 0,
            "rappels_aujourdhui": kpi_row["rappels_aujourdhui"] or 0,
            "rappels_en_retard": kpi_row["rappels_en_retard"] or 0,
        },
        "filters": {
            "gouvernorats": govs,
            "sources": sources,
            "categories": categories,
            "mots_cles": mots_cles,
        },
    }


def update_prospect(
    prospect_id: int,
    statut: Optional[str] = None,
    note: Optional[str] = None,
    favori: Optional[bool] = None,
    date_rappel: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Met à jour immédiatement le statut, la note, le favori et/ou la date de rappel."""
    updates = []
    params: list[Any] = []

    if statut is not None:
        if statut not in STATUTS_PROSPECTION:
            raise ValueError(f"Statut invalide: {statut}")
        updates.append("statut = ?")
        params.append(statut)
        if favori is None and statut in ("À appeler", "Contacté", "Intéressé"):
            updates.append("favori = 1")

    if note is not None:
        updates.append("note = ?")
        params.append(note)

    if favori is not None:
        updates.append("favori = ?")
        params.append(1 if favori else 0)

    if date_rappel is not None:
        updates.append("date_rappel = ?")
        params.append(date_rappel.strip())

    if not updates:
        return None

    params.append(prospect_id)
    with get_connection() as conn:
        conn.execute(
            f"UPDATE prospects SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT id, nom, activite, categorie, mot_cle, gouvernorat, ville,
                   telephone, telephone_digits, source, url_source, statut,
                   note, date_ajout, favori, search_batch, date_rappel
            FROM prospects WHERE id = ?
            """,
            (prospect_id,),
        ).fetchone()
        return dict(row) if row else None


def get_setting(key: str, default: str = "") -> str:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT value FROM app_settings WHERE key = ?",
            (key,),
        ).fetchone()
        return row["value"] if row else default


def set_setting(key: str, value: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO app_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )
        conn.commit()


def cleanup_unretained(scope: str = "all") -> int:
    """
    Supprime les prospects non retenus (favori = 0 et statut = 'Nouveau' ou 'Non intéressé').
    Les favoris et statuts retenus (À appeler, Contacté, Intéressé) sont toujours conservés.
    """
    with get_connection() as conn:
        if scope == "latest":
            latest = get_latest_batch(conn)
            if latest:
                cur = conn.execute(
                    """
                    DELETE FROM prospects
                    WHERE search_batch = ?
                      AND favori = 0
                      AND statut IN ('Nouveau', 'Non intéressé')
                    """,
                    (latest,),
                )
                conn.commit()
                return cur.rowcount

        cur = conn.execute(
            """
            DELETE FROM prospects
            WHERE favori = 0
              AND statut IN ('Nouveau', 'Non intéressé')
            """
        )
        conn.commit()
        return cur.rowcount


def delete_prospect(prospect_id: int) -> bool:
    """Supprime un prospect par ID."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM prospects WHERE id = ?", (prospect_id,))
        conn.commit()
        return cur.rowcount > 0
