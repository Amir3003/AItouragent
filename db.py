"""SQLite persistence for Altolite AI: versioned schema, catalog, sessions and leads.

All functions here are synchronous and must be called from async code through
`starlette.concurrency.run_in_threadpool` so the event loop is never blocked.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

from schemas import Hotel, SessionState

logger = logging.getLogger("altolite_ai.db")

# Each entry upgrades the schema by one `PRAGMA user_version` step.
MIGRATIONS: list[str] = [
    # v1 — base schema
    """
    CREATE TABLE IF NOT EXISTS hotels (
        hotel_id TEXT PRIMARY KEY,
        country  TEXT NOT NULL,
        name     TEXT NOT NULL,
        data     TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS idx_hotels_country ON hotels(country);

    CREATE TABLE IF NOT EXISTS sessions (
        session_id TEXT PRIMARY KEY,
        data       TEXT NOT NULL,
        created_at INTEGER NOT NULL,
        updated_at INTEGER NOT NULL,
        expires_at INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_ts INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        client_name TEXT NOT NULL,
        phone TEXT NOT NULL,
        phone_digits TEXT NOT NULL,
        hotel_id TEXT NOT NULL,
        hotel_name TEXT NOT NULL,
        destination TEXT NOT NULL,
        departure_city TEXT NOT NULL,
        check_in TEXT NOT NULL,
        check_out TEXT NOT NULL,
        nights INTEGER NOT NULL,
        adults INTEGER NOT NULL,
        children INTEGER NOT NULL,
        children_ages TEXT NOT NULL,
        meal_plan TEXT NOT NULL,
        room_id TEXT NOT NULL,
        room_name TEXT NOT NULL,
        flight_info TEXT NOT NULL,
        hotel_price_kzt INTEGER NOT NULL,
        meal_price_kzt INTEGER NOT NULL,
        flight_price_kzt INTEGER NOT NULL,
        total_price_kzt INTEGER NOT NULL,
        total_price_usd INTEGER NOT NULL,
        comment TEXT,
        status TEXT NOT NULL DEFAULT 'new',
        notification_status TEXT NOT NULL DEFAULT 'pending_notification',
        session_id TEXT
    );
    """,
    # v2 — indexes for cleanup, dedupe and manager views
    """
    CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);
    CREATE INDEX IF NOT EXISTS idx_leads_created ON leads(created_ts);
    CREATE INDEX IF NOT EXISTS idx_leads_dedupe ON leads(phone_digits, hotel_id, check_in);
    """,
    # v3 — passport qualification and lead readiness grade (all nullable: old rows stay valid)
    """
    ALTER TABLE leads ADD COLUMN has_valid_passports INTEGER NULL;
    ALTER TABLE leads ADD COLUMN passport_notes TEXT NULL;
    ALTER TABLE leads ADD COLUMN lead_grade TEXT NULL;
    """,
    # v4 — manager CRM: key/value settings (exchange rates) that survive restarts. The CRM columns of `leads`
    # (manager_note, updated_at) are added by `_ensure_lead_columns`, which checks PRAGMA table_info first.
    """
    CREATE TABLE IF NOT EXISTS app_settings (
        key        TEXT PRIMARY KEY,
        value      TEXT NOT NULL,
        updated_at INTEGER NOT NULL
    );
    """,
]
LEAD_STATUSES = ("new", "in_progress", "booked", "rejected")
# (column, DDL) — added only when missing, so the migration is safe on a database that already has them.
LEAD_CRM_COLUMNS = (
    ("status", "TEXT NOT NULL DEFAULT 'new'"),
    ("manager_note", "TEXT NOT NULL DEFAULT ''"),
    ("updated_at", "TEXT NULL"),
)
SCHEMA_VERSION = len(MIGRATIONS)


class Database:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    # ── connections ──────────────────────────────────────────────────────────
    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        """Open a connection; commit on success, roll back on error, always close."""
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # ── schema / seed ────────────────────────────────────────────────────────
    def migrate(self) -> int:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        conn = self.connect()
        try:
            conn.execute("PRAGMA journal_mode = WAL")  # persistent; set once at startup
            current = conn.execute("PRAGMA user_version").fetchone()[0]
            for version in range(current, SCHEMA_VERSION):
                conn.executescript(MIGRATIONS[version])
                conn.execute(f"PRAGMA user_version = {version + 1}")
                logger.info("db_migrated version=%s", version + 1)
            self._ensure_lead_columns(conn)
            conn.commit()
            return conn.execute("PRAGMA user_version").fetchone()[0]
        finally:
            conn.close()

    @staticmethod
    def _ensure_lead_columns(conn: sqlite3.Connection) -> None:
        """Idempotent ALTER TABLE for the CRM columns; existing leads keep their data (status 'new', empty note)."""
        existing = {row[1] for row in conn.execute("PRAGMA table_info(leads)")}
        for column, ddl in LEAD_CRM_COLUMNS:
            if column not in existing:
                conn.execute(f"ALTER TABLE leads ADD COLUMN {column} {ddl}")
                logger.info("db_column_added table=leads column=%s", column)

    def seed_hotels(self, hotels: Iterable[Hotel]) -> int:
        """Idempotent seed: only fills an EMPTY catalog, never wipes existing rows."""
        rows = [(h.id, h.country, h.name, h.model_dump_json()) for h in hotels]
        with self.session() as conn:
            if conn.execute("SELECT COUNT(*) FROM hotels").fetchone()[0] > 0:
                self._refresh_media(conn, hotels)
                return 0
            conn.executemany(
                "INSERT OR IGNORE INTO hotels (hotel_id, country, name, data) VALUES (?, ?, ?, ?)", rows
            )
            return len(rows)

    @staticmethod
    def _refresh_media(conn: sqlite3.Connection, hotels: Iterable[Hotel]) -> None:
        """Photos are code-owned: refresh only the image fields of stored hotels, leave every other edit alone."""
        for h in hotels:
            row = conn.execute("SELECT data FROM hotels WHERE hotel_id = ?", (h.id,)).fetchone()
            if row is None:
                continue
            data = json.loads(row["data"])
            media = {"image_url": h.image_url, "gallery_images": list(h.gallery_images),
                     "rooms": data.get("rooms", [])}
            fresh_rooms = {r.id: list(r.images) for r in h.rooms}
            for room in media["rooms"]:
                if room.get("id") in fresh_rooms:
                    room["images"] = fresh_rooms[room["id"]]
            if all(data.get(k) == v for k, v in media.items()):
                continue
            data.update(media)
            conn.execute("UPDATE hotels SET data = ? WHERE hotel_id = ?", (json.dumps(data, ensure_ascii=False), h.id))

    def load_hotels(self) -> list[Hotel]:
        with self.session() as conn:
            rows = conn.execute("SELECT data FROM hotels ORDER BY hotel_id").fetchall()
        return [Hotel.model_validate_json(r["data"]) for r in rows]

    def count_hotels(self) -> int:
        with self.session() as conn:
            return conn.execute("SELECT COUNT(*) FROM hotels").fetchone()[0]

    # ── sessions ─────────────────────────────────────────────────────────────
    def get_session(self, session_id: str, now: Optional[int] = None) -> Optional[SessionState]:
        now = int(now if now is not None else time.time())
        with self.session() as conn:
            row = conn.execute(
                "SELECT data FROM sessions WHERE session_id = ? AND expires_at > ?", (session_id, now)
            ).fetchone()
        if row is None:
            return None
        try:
            return SessionState.model_validate_json(row["data"])
        except Exception as exc:  # schema drift: start fresh instead of failing the request
            logger.warning("session_restore_failed type=%s", type(exc).__name__)
            return None

    def save_session(self, session_id: str, state: SessionState, ttl_s: int, now: Optional[int] = None) -> None:
        now = int(now if now is not None else time.time())
        with self.session() as conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id, data, created_at, updated_at, expires_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    data = excluded.data,
                    updated_at = excluded.updated_at,
                    expires_at = excluded.expires_at
                """,
                (session_id, state.model_dump_json(), now, now, now + ttl_s),
            )

    def delete_session(self, session_id: str) -> None:
        with self.session() as conn:
            conn.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))

    def purge_expired_sessions(self, now: Optional[int] = None) -> int:
        now = int(now if now is not None else time.time())
        with self.session() as conn:
            return conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,)).rowcount

    def count_sessions(self) -> int:
        with self.session() as conn:
            return conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]

    # ── leads ────────────────────────────────────────────────────────────────
    def find_recent_duplicate_lead(
        self, phone_digits: str, hotel_id: str, check_in: str, since_ts: int
    ) -> Optional[sqlite3.Row]:
        with self.session() as conn:
            return conn.execute(
                """
                SELECT * FROM leads
                WHERE phone_digits = ? AND hotel_id = ? AND check_in = ? AND created_ts >= ?
                ORDER BY id DESC LIMIT 1
                """,
                (phone_digits, hotel_id, check_in, since_ts),
            ).fetchone()

    def insert_lead(self, values: dict[str, Any]) -> int:
        columns = [
            "created_ts", "client_name", "phone", "phone_digits", "hotel_id", "hotel_name", "destination",
            "departure_city", "check_in", "check_out", "nights", "adults", "children", "children_ages",
            "meal_plan", "room_id", "room_name", "flight_info", "hotel_price_kzt", "meal_price_kzt",
            "flight_price_kzt", "total_price_kzt", "total_price_usd", "comment", "session_id",
            "has_valid_passports", "passport_notes", "lead_grade",
        ]
        payload = {**values, "children_ages": json.dumps(values["children_ages"])}
        with self.session() as conn:
            cursor = conn.execute(
                f"INSERT INTO leads ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})",
                [payload.get(c) for c in columns],
            )
            return int(cursor.lastrowid)

    def set_lead_notification(self, lead_id: int, status: str) -> None:
        with self.session() as conn:
            conn.execute("UPDATE leads SET notification_status = ? WHERE id = ?", (status, lead_id))

    def get_lead(self, lead_id: int) -> Optional[sqlite3.Row]:
        with self.session() as conn:
            return conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()


    # ── manager CRM: leads ───────────────────────────────────────────────────
    def list_leads(self, limit: int = 1000) -> list[dict[str, Any]]:
        with self.session() as conn:
            rows = conn.execute("SELECT * FROM leads ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [self._lead_dict(r) for r in rows]

    @staticmethod
    def _lead_dict(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        try:
            data["children_ages"] = json.loads(data.get("children_ages") or "[]")
        except ValueError:
            data["children_ages"] = []
        data["manager_note"] = data.get("manager_note") or ""
        if data.get("has_valid_passports") is not None:
            data["has_valid_passports"] = bool(data["has_valid_passports"])
        return data

    def lead_stats(self) -> dict[str, int]:
        with self.session() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS total,
                       COALESCE(SUM(status = 'new'), 0) AS new_count,
                       COALESCE(SUM(status = 'in_progress'), 0) AS in_progress_count,
                       COALESCE(SUM(status = 'booked'), 0) AS booked_count,
                       COALESCE(SUM(status = 'rejected'), 0) AS rejected_count,
                       COALESCE(SUM(CASE WHEN status != 'rejected' THEN total_price_kzt END), 0) AS total_budget_kzt,
                       COALESCE(SUM(CASE WHEN status = 'booked' THEN total_price_kzt END), 0) AS booked_budget_kzt,
                       COALESCE(SUM(lead_grade = 'hot' AND status != 'rejected'), 0) AS hot_count
                FROM leads
                """
            ).fetchone()
        return {k: int(row[k]) for k in row.keys()}

    def update_lead(self, lead_id: int, *, status: Optional[str] = None, manager_note: Optional[str] = None) -> Optional[dict[str, Any]]:
        if status is not None and status not in LEAD_STATUSES:
            raise ValueError(f"unknown lead status: {status}")
        sets, args = [], []
        if status is not None:
            sets.append("status = ?")
            args.append(status)
        if manager_note is not None:
            sets.append("manager_note = ?")
            args.append(manager_note)
        with self.session() as conn:
            if sets:
                sets.append("updated_at = CURRENT_TIMESTAMP")
                cursor = conn.execute(f"UPDATE leads SET {', '.join(sets)} WHERE id = ?", [*args, lead_id])
                if cursor.rowcount == 0:
                    return None
            row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        return None if row is None else self._lead_dict(row)

    def delete_lead(self, lead_id: int) -> bool:
        with self.session() as conn:
            return conn.execute("DELETE FROM leads WHERE id = ?", (lead_id,)).rowcount > 0

    # ── manager CRM: settings and catalog edits ──────────────────────────────
    def get_settings(self) -> dict[str, str]:
        with self.session() as conn:
            return {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM app_settings")}

    def set_settings(self, values: dict[str, str], now: Optional[int] = None) -> None:
        now = int(now if now is not None else time.time())
        with self.session() as conn:
            conn.executemany(
                """
                INSERT INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                [(k, str(v), now) for k, v in values.items()],
            )

    def save_hotel(self, hotel: Hotel) -> bool:
        """Persist an edited catalog hotel (the JSON document is the source of truth)."""
        with self.session() as conn:
            return conn.execute("UPDATE hotels SET data = ?, name = ? WHERE hotel_id = ?",
                                (hotel.model_dump_json(), hotel.name, hotel.id)).rowcount > 0
