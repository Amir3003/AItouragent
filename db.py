"""Persistence for Lanvek AI: versioned schema, catalog, sessions and leads.

Two backends behind one `Database` API: SQLite (a file path; local development, tests, Docker volume) and
PostgreSQL (a `postgres://` / `postgresql://` URL, e.g. Neon; the choice that survives redeploys on hosts without
a disk). SQL is written once with `?` placeholders; the PostgreSQL adapter rewrites them to `%s`.

All functions here are synchronous and must be called from async code through
`starlette.concurrency.run_in_threadpool` so the event loop is never blocked.
"""

from __future__ import annotations

import json
import logging
import secrets
import sqlite3
import threading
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
    # v5 — agent cabinet: passport scans live in the database (a Render container has no durable disk). The agent
    # columns of `leads` (tour_operator, tourists_json, upload_token, ...) are added by `_ensure_lead_columns`.
    """
    CREATE TABLE IF NOT EXISTS lead_documents (
        id          INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id     INTEGER NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
        doc_type    TEXT NOT NULL DEFAULT 'passport',
        filename    TEXT NOT NULL,
        mime_type   TEXT NOT NULL,
        size_bytes  INTEGER NOT NULL,
        file_bytes  BLOB NOT NULL,
        uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS idx_lead_documents_lead ON lead_documents(lead_id);
    """,
    # v6 — AI chat history: every guest message and assistant reply, linked to the lead once the guest leaves a request.
    # `leads.session_id` already exists since v1, so the link can also be rebuilt from the session id.
    """
    CREATE TABLE IF NOT EXISTS chat_messages (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        lead_id    INTEGER NULL REFERENCES leads(id) ON DELETE SET NULL,
        role       TEXT NOT NULL,
        content    TEXT NOT NULL,
        meta_json  TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages(session_id, id);
    CREATE INDEX IF NOT EXISTS idx_chat_messages_lead ON chat_messages(lead_id);
    """,
]
LEAD_STATUSES = ("new", "in_progress", "booked", "rejected")
# (column, DDL) — added only when missing, so the migration is safe on a database that already has them.
LEAD_CRM_COLUMNS = (
    ("status", "TEXT NOT NULL DEFAULT 'new'"),
    ("manager_note", "TEXT NOT NULL DEFAULT ''"),
    ("updated_at", "TEXT NULL"),
    # agent cabinet
    ("tour_operator", "TEXT NULL"),
    ("operator_booking_ref", "TEXT NULL"),
    ("contract_number", "TEXT NULL"),
    ("customer_iin", "TEXT NULL"),
    ("customer_address", "TEXT NULL"),
    ("tourists_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("upload_token", "TEXT NULL"),
    # consent to the Privacy Policy: UTC time ("YYYY-MM-DD HH:MM:SS") when the guest ticked the box; NULL on leads created before it existed
    ("consent_accepted_at", "TEXT NULL"),
)
MAX_DOCUMENT_BYTES = 8 * 1024 * 1024
MAX_CHAT_CONTENT = 4000
MAX_CHAT_META = 2000
LEAD_EDITABLE = ("status", "manager_note", "tour_operator", "operator_booking_ref", "customer_iin", "customer_address")
SCHEMA_VERSION = len(MIGRATIONS)

# PostgreSQL twin of MIGRATIONS (same versions, same columns). Version is tracked in `schema_version`.
_PG_NOW_TEXT = "to_char(timezone('utc', now()), 'YYYY-MM-DD HH24:MI:SS')"  # same text format as SQLite CURRENT_TIMESTAMP
PG_MIGRATIONS: list[str] = [
    f"""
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
        created_at BIGINT NOT NULL,
        updated_at BIGINT NOT NULL,
        expires_at BIGINT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS leads (
        id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        created_ts BIGINT NOT NULL,
        created_at TEXT NOT NULL DEFAULT {_PG_NOW_TEXT},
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
        hotel_price_kzt BIGINT NOT NULL,
        meal_price_kzt BIGINT NOT NULL,
        flight_price_kzt BIGINT NOT NULL,
        total_price_kzt BIGINT NOT NULL,
        total_price_usd BIGINT NOT NULL,
        comment TEXT,
        status TEXT NOT NULL DEFAULT 'new',
        notification_status TEXT NOT NULL DEFAULT 'pending_notification',
        session_id TEXT
    );
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);
    CREATE INDEX IF NOT EXISTS idx_leads_created ON leads(created_ts);
    CREATE INDEX IF NOT EXISTS idx_leads_dedupe ON leads(phone_digits, hotel_id, check_in);
    """,
    """
    ALTER TABLE leads ADD COLUMN IF NOT EXISTS has_valid_passports BOOLEAN NULL;
    ALTER TABLE leads ADD COLUMN IF NOT EXISTS passport_notes TEXT NULL;
    ALTER TABLE leads ADD COLUMN IF NOT EXISTS lead_grade TEXT NULL;
    """,
    """
    CREATE TABLE IF NOT EXISTS app_settings (
        key        TEXT PRIMARY KEY,
        value      TEXT NOT NULL,
        updated_at BIGINT NOT NULL
    );
    """,
    f"""
    CREATE TABLE IF NOT EXISTS lead_documents (
        id          BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        lead_id     BIGINT NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
        doc_type    TEXT NOT NULL DEFAULT 'passport',
        filename    TEXT NOT NULL,
        mime_type   TEXT NOT NULL,
        size_bytes  INTEGER NOT NULL,
        file_bytes  BYTEA NOT NULL,
        uploaded_at TEXT NOT NULL DEFAULT {_PG_NOW_TEXT}
    );
    CREATE INDEX IF NOT EXISTS idx_lead_documents_lead ON lead_documents(lead_id);
    """,
    f"""
    CREATE TABLE IF NOT EXISTS chat_messages (
        id         BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
        session_id TEXT NOT NULL,
        lead_id    BIGINT NULL REFERENCES leads(id) ON DELETE SET NULL,
        role       TEXT NOT NULL,
        content    TEXT NOT NULL,
        meta_json  TEXT NOT NULL DEFAULT '{{}}',
        created_at TEXT NOT NULL DEFAULT {_PG_NOW_TEXT}
    );
    CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages(session_id, id);
    CREATE INDEX IF NOT EXISTS idx_chat_messages_lead ON chat_messages(lead_id);
    """,
]
assert len(PG_MIGRATIONS) == SCHEMA_VERSION
_PG_MIGRATION_LOCK = 727401  # advisory lock key: two instances starting together migrate one after the other


def is_postgres_url(target: Any) -> bool:
    return str(target).startswith(("postgres://", "postgresql://"))


class _PgRow(dict):
    """Row that reads like sqlite3.Row: by column name, by position, `.keys()`, `dict(row)`."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


def _pg_row_factory(cursor):
    names = [c.name for c in (cursor.description or [])]

    def make_row(values):
        return _PgRow(zip(names, values))

    return make_row


def pg_connect_kwargs() -> dict[str, Any]:
    """Options for every PostgreSQL connection. sslcertmode=disable: the container runs as an unprivileged user whose
    HOME is still /root, so libpq would otherwise fail on the unreadable ~/.postgresql/postgresql.crt it looks for
    (managed servers such as Neon authenticate with a password, never with a client certificate)."""
    return {"row_factory": _pg_row_factory, "prepare_threshold": None,   # no server-side prepared statements (poolers reject them)
            "connect_timeout": 10, "sslcertmode": "disable"}


def _to_pg(sql: str) -> str:
    return sql.replace("%", "%%").replace("?", "%s")


class _PgConn:
    """The slice of the sqlite3 connection API this module uses, on top of a psycopg connection."""

    def __init__(self, raw) -> None:
        self._raw = raw

    def execute(self, sql: str, params=None):
        if params:
            return self._raw.execute(_to_pg(sql), params)
        return self._raw.execute(sql)  # no parameters: psycopg also accepts multi-statement scripts

    def executemany(self, sql: str, seq):
        cursor = self._raw.cursor()
        cursor.executemany(_to_pg(sql), seq)
        return cursor



class Database:
    def __init__(self, target: Path | str) -> None:
        self.postgres = is_postgres_url(target)
        self.path: Optional[Path] = None if self.postgres else Path(target)
        self.url: Optional[str] = str(target) if self.postgres else None   # holds the password: never log it
        self._pool = None
        self._pool_lock = threading.Lock()

    @property
    def backend(self) -> str:
        return "postgres" if self.postgres else "sqlite"

    # SQL fragments that differ between the backends
    @property
    def _now_text(self) -> str:
        return _PG_NOW_TEXT if self.postgres else "CURRENT_TIMESTAMP"

    @property
    def _binary_order(self) -> str:
        return ' COLLATE "C"' if self.postgres else ""   # same ordering as SQLite regardless of the server locale

    # ── connections ──────────────────────────────────────────────────────────
    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _get_pool(self):
        if self._pool is None:
            with self._pool_lock:
                if self._pool is None:
                    from psycopg_pool import ConnectionPool  # imported lazily: SQLite-only installs do not need it

                    pool = ConnectionPool(
                        self.url, min_size=1, max_size=5, open=False, name="altolite-db", timeout=20,
                        max_idle=240, check=ConnectionPool.check_connection,   # drops connections the host closed while idle
                        kwargs=pg_connect_kwargs(),
                    )
                    try:
                        pool.open(wait=True, timeout=30)
                    except Exception as exc:
                        pool.close()
                        # psycopg's own messages carry host and reason but never the password
                        raise RuntimeError(f"PostgreSQL is unreachable: {type(exc).__name__}; see the psycopg.pool warnings above") from exc
                    self._pool = pool
        return self._pool

    def close(self) -> None:
        pool, self._pool = self._pool, None
        if pool is not None:
            pool.close()

    @contextmanager
    def session(self) -> Iterator[Any]:
        """Open a connection; commit on success, roll back on error, always release."""
        if self.postgres:
            with self._get_pool().connection() as raw:   # the pool commits / rolls back and takes the connection back
                yield _PgConn(raw)
            return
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
        if self.postgres:
            return self._migrate_postgres()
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

    def _migrate_postgres(self) -> int:
        with self.session() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(?)", (_PG_MIGRATION_LOCK,))
            conn.execute("CREATE TABLE IF NOT EXISTS schema_version (id INTEGER PRIMARY KEY, version INTEGER NOT NULL)")
            row = conn.execute("SELECT version FROM schema_version WHERE id = 1").fetchone()
            current = row["version"] if row else 0
            for version in range(current, SCHEMA_VERSION):
                conn.execute(PG_MIGRATIONS[version])
                conn.execute(
                    "INSERT INTO schema_version (id, version) VALUES (1, ?) "
                    "ON CONFLICT (id) DO UPDATE SET version = excluded.version", (version + 1,))
                logger.info("db_migrated version=%s", version + 1)
            self._ensure_lead_columns(conn)
        return SCHEMA_VERSION

    def _ensure_lead_columns(self, conn) -> None:
        """Idempotent ALTER TABLE for the CRM columns; existing leads keep their data (status 'new', empty note)."""
        if self.postgres:
            for column, ddl in LEAD_CRM_COLUMNS:
                conn.execute(f"ALTER TABLE leads ADD COLUMN IF NOT EXISTS {column} {ddl}")
        else:
            existing = {row[1] for row in conn.execute("PRAGMA table_info(leads)")}
            for column, ddl in LEAD_CRM_COLUMNS:
                if column not in existing:
                    conn.execute(f"ALTER TABLE leads ADD COLUMN {column} {ddl}")
                    logger.info("db_column_added table=leads column=%s", column)
        self._backfill_lead_identity(conn)

    @staticmethod
    def contract_number_for(lead_id: int, year: int) -> str:
        return f"ALT-{year}-{int(lead_id):04d}"

    def _backfill_lead_identity(self, conn) -> None:
        """Leads created before the agent cabinet get a contract number and an upload token."""
        rows = conn.execute("SELECT id, created_ts FROM leads WHERE contract_number IS NULL OR upload_token IS NULL").fetchall()
        for row in rows:
            year = time.gmtime(int(row["created_ts"])).tm_year
            conn.execute(
                "UPDATE leads SET contract_number = COALESCE(contract_number, ?), upload_token = COALESCE(upload_token, ?) WHERE id = ?",
                (self.contract_number_for(row["id"], year), secrets.token_urlsafe(24), row["id"]))

    def seed_hotels(self, hotels: Iterable[Hotel]) -> int:
        """Idempotent seed. An EMPTY catalog is filled completely; a NON-empty one is only topped up with hotels whose
        `hotel_id` is missing (e.g. the new destinations after a release). Stored rows - and every edit a manager made to
        them in /admin - are never overwritten; only code-owned photo fields are refreshed. Returns the rows inserted."""
        hotels = list(hotels)
        rows = [(h.id, h.country, h.name, h.model_dump_json()) for h in hotels]
        with self.session() as conn:
            existing = {r["hotel_id"] for r in conn.execute("SELECT hotel_id FROM hotels").fetchall()}
            missing = [row for row in rows if row[0] not in existing]
            if missing:
                conn.executemany(
                    "INSERT INTO hotels (hotel_id, country, name, data) VALUES (?, ?, ?, ?) ON CONFLICT (hotel_id) DO NOTHING",
                    missing,
                )
            if existing:
                self._refresh_media(conn, [h for h in hotels if h.id in existing])
            return len(missing)

    @staticmethod
    def _refresh_media(conn: Any, hotels: Iterable[Hotel]) -> None:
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
            rows = conn.execute(f"SELECT data FROM hotels ORDER BY hotel_id{self._binary_order}").fetchall()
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
    ) -> Optional[Any]:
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
            "has_valid_passports", "passport_notes", "lead_grade", "upload_token", "consent_accepted_at",
        ]
        payload = {**values, "children_ages": json.dumps(values["children_ages"]),
                   "upload_token": values.get("upload_token") or secrets.token_urlsafe(24),
                   "consent_accepted_at": values.get("consent_accepted_at")}
        with self.session() as conn:
            sql = f"INSERT INTO leads ({', '.join(columns)}) VALUES ({', '.join('?' for _ in columns)})"
            args = [payload.get(c) for c in columns]
            if self.postgres:
                lead_id = int(conn.execute(sql + " RETURNING id", args).fetchone()["id"])
            else:
                lead_id = int(conn.execute(sql, args).lastrowid)
            year = time.gmtime(int(values["created_ts"])).tm_year
            conn.execute("UPDATE leads SET contract_number = ? WHERE id = ?", (self.contract_number_for(lead_id, year), lead_id))
            return lead_id

    def set_lead_notification(self, lead_id: int, status: str) -> None:
        with self.session() as conn:
            conn.execute("UPDATE leads SET notification_status = ? WHERE id = ?", (status, lead_id))

    def get_lead(self, lead_id: int) -> Optional[Any]:
        with self.session() as conn:
            return conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()


    # ── manager CRM: leads ───────────────────────────────────────────────────
    def list_leads(self, limit: int = 1000) -> list[dict[str, Any]]:
        with self.session() as conn:
            rows = conn.execute("SELECT * FROM leads ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [self._lead_dict(r) for r in rows]

    @staticmethod
    def _lead_dict(row: Any) -> dict[str, Any]:
        data = dict(row)
        try:
            data["children_ages"] = json.loads(data.get("children_ages") or "[]")
        except ValueError:
            data["children_ages"] = []
        data["manager_note"] = data.get("manager_note") or ""
        try:
            tourists = json.loads(data.get("tourists_json") or "[]")
            data["tourists"] = tourists if isinstance(tourists, list) else []
        except ValueError:
            data["tourists"] = []
        for key in ("tour_operator", "operator_booking_ref", "customer_iin", "customer_address"):
            data[key] = data.get(key) or ""
        if data.get("has_valid_passports") is not None:
            data["has_valid_passports"] = bool(data["has_valid_passports"])
        return data

    def lead_stats(self) -> dict[str, int]:
        with self.session() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS total,
                       COALESCE(SUM(CASE WHEN status = 'new' THEN 1 ELSE 0 END), 0) AS new_count,
                       COALESCE(SUM(CASE WHEN status = 'in_progress' THEN 1 ELSE 0 END), 0) AS in_progress_count,
                       COALESCE(SUM(CASE WHEN status = 'booked' THEN 1 ELSE 0 END), 0) AS booked_count,
                       COALESCE(SUM(CASE WHEN status = 'rejected' THEN 1 ELSE 0 END), 0) AS rejected_count,
                       COALESCE(SUM(CASE WHEN status != 'rejected' THEN total_price_kzt END), 0) AS total_budget_kzt,
                       COALESCE(SUM(CASE WHEN status = 'booked' THEN total_price_kzt END), 0) AS booked_budget_kzt,
                       COALESCE(SUM(CASE WHEN lead_grade = 'hot' AND status != 'rejected' THEN 1 ELSE 0 END), 0) AS hot_count
                FROM leads
                """
            ).fetchone()
        return {k: int(row[k]) for k in row.keys()}

    def update_lead(self, lead_id: int, *, tourists: Optional[list[dict[str, Any]]] = None,
                    **fields: Optional[str]) -> Optional[dict[str, Any]]:
        """Update the manager-editable columns (`LEAD_EDITABLE`) and/or the tourists list; None leaves a field as it is."""
        unknown = set(fields) - set(LEAD_EDITABLE)
        if unknown:
            raise ValueError(f"unknown lead field: {sorted(unknown)[0]}")
        if fields.get("status") is not None and fields["status"] not in LEAD_STATUSES:
            raise ValueError(f"unknown lead status: {fields['status']}")
        sets, args = [], []
        for column in LEAD_EDITABLE:
            if fields.get(column) is not None:
                sets.append(f"{column} = ?")
                args.append(fields[column])
        if tourists is not None:
            sets.append("tourists_json = ?")
            args.append(json.dumps(tourists, ensure_ascii=False))
        with self.session() as conn:
            if sets:
                sets.append(f"updated_at = {self._now_text}")
                cursor = conn.execute(f"UPDATE leads SET {', '.join(sets)} WHERE id = ?", [*args, lead_id])
                if cursor.rowcount == 0:
                    return None
            row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        return None if row is None else self._lead_dict(row)

    def set_lead_tourists(self, lead_id: int, *, customer_iin: Optional[str], customer_address: Optional[str],
                          tourists: Optional[list[dict[str, Any]]]) -> bool:
        """Passport form filled in by the client on the site; a missing part is left as the manager has it."""
        sets: list[str] = []
        args: list[Any] = []
        if tourists:
            sets.append("tourists_json = ?")
            args.append(json.dumps(tourists, ensure_ascii=False))
        for column, value in (("customer_iin", customer_iin), ("customer_address", customer_address)):
            if value:
                sets.append(f"{column} = ?")
                args.append(value)
        with self.session() as conn:
            return conn.execute(f"UPDATE leads SET {', '.join(sets)}, updated_at = {self._now_text} WHERE id = ?",
                                [*args, lead_id]).rowcount > 0

    def lead_upload_token_ok(self, lead_id: int, token: str) -> bool:
        import hmac

        with self.session() as conn:
            row = conn.execute("SELECT upload_token FROM leads WHERE id = ?", (lead_id,)).fetchone()
        stored = (row["upload_token"] if row else None) or ""
        return bool(stored) and bool(token) and hmac.compare_digest(stored.encode(), str(token).encode())

    # ── agent cabinet: passport scans ────────────────────────────────────────
    _DOC_META = "id, lead_id, doc_type, filename, mime_type, size_bytes, uploaded_at"

    def add_lead_document(self, lead_id: int, doc_type: str, filename: str, mime_type: str, data: bytes) -> int:
        if len(data) > MAX_DOCUMENT_BYTES:
            raise ValueError("document is larger than 8 MB")
        sql = ("INSERT INTO lead_documents (lead_id, doc_type, filename, mime_type, size_bytes, file_bytes) "
               "VALUES (?, ?, ?, ?, ?, ?)")
        args = [lead_id, doc_type, filename, mime_type, len(data), data]
        with self.session() as conn:
            if self.postgres:
                return int(conn.execute(sql + " RETURNING id", args).fetchone()["id"])
            return int(conn.execute(sql, args).lastrowid)

    def list_lead_documents(self, lead_id: int) -> list[dict[str, Any]]:
        with self.session() as conn:
            rows = conn.execute(f"SELECT {self._DOC_META} FROM lead_documents WHERE lead_id = ? ORDER BY id", (lead_id,)).fetchall()
        return [dict(r) for r in rows]

    def document_counts(self) -> dict[int, int]:
        with self.session() as conn:
            rows = conn.execute("SELECT lead_id, COUNT(*) AS n FROM lead_documents GROUP BY lead_id").fetchall()
        return {int(r["lead_id"]): int(r["n"]) for r in rows}

    def count_lead_documents(self, lead_id: int) -> int:
        with self.session() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM lead_documents WHERE lead_id = ?", (lead_id,)).fetchone()[0])

    def get_lead_document(self, lead_id: int, doc_id: int) -> Optional[dict[str, Any]]:
        with self.session() as conn:
            row = conn.execute(f"SELECT {self._DOC_META}, file_bytes FROM lead_documents WHERE id = ? AND lead_id = ?",
                               (doc_id, lead_id)).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["file_bytes"] = bytes(data["file_bytes"])
        return data

    def all_lead_documents(self, lead_id: int) -> list[dict[str, Any]]:
        with self.session() as conn:
            rows = conn.execute(f"SELECT {self._DOC_META}, file_bytes FROM lead_documents WHERE lead_id = ? ORDER BY id",
                                (lead_id,)).fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["file_bytes"] = bytes(item["file_bytes"])
            out.append(item)
        return out

    def delete_lead_document(self, lead_id: int, doc_id: int) -> bool:
        with self.session() as conn:
            return conn.execute("DELETE FROM lead_documents WHERE id = ? AND lead_id = ?", (doc_id, lead_id)).rowcount > 0

    # ── AI chat history ──────────────────────────────────────────────────────
    def add_chat_messages(self, session_id: str, rows: list[tuple[str, str, dict[str, Any]]]) -> None:
        """Append (role, content, meta) rows. A session that already has a lead keeps linking new messages to it."""
        if not rows:
            return
        with self.session() as conn:
            lead = conn.execute("SELECT id FROM leads WHERE session_id = ? ORDER BY id DESC LIMIT 1", (session_id,)).fetchone()
            lead_id = int(lead["id"]) if lead else None
            for role, content, meta in rows:
                conn.execute(
                    "INSERT INTO chat_messages (session_id, lead_id, role, content, meta_json) VALUES (?, ?, ?, ?, ?)",
                    (session_id, lead_id, role, content[:MAX_CHAT_CONTENT],
                     json.dumps(meta, ensure_ascii=False, default=str)[:MAX_CHAT_META]))

    def link_chat_to_lead(self, session_id: str, lead_id: int) -> int:
        """Attach every message of the session to the lead the guest has just left. Returns the number of messages linked."""
        if not session_id:
            return 0
        with self.session() as conn:
            return conn.execute("UPDATE chat_messages SET lead_id = ? WHERE session_id = ?", (lead_id, session_id)).rowcount

    @staticmethod
    def _chat_row(row: Any) -> dict[str, Any]:
        data = dict(row)
        try:
            data["meta"] = json.loads(data.pop("meta_json", "{}") or "{}")
        except ValueError:
            data["meta"] = {}
        return data

    def lead_chat(self, lead_id: int) -> list[dict[str, Any]]:
        with self.session() as conn:
            lead = conn.execute("SELECT session_id FROM leads WHERE id = ?", (lead_id,)).fetchone()
            rows = conn.execute("SELECT * FROM chat_messages WHERE lead_id = ? ORDER BY id", (lead_id,)).fetchall()
            if not rows and lead and lead["session_id"]:
                rows = conn.execute("SELECT * FROM chat_messages WHERE session_id = ? ORDER BY id", (lead["session_id"],)).fetchall()
        return [self._chat_row(r) for r in rows]

    def lead_chat_counts(self) -> dict[int, int]:
        with self.session() as conn:
            rows = conn.execute("SELECT lead_id, COUNT(*) AS n FROM chat_messages WHERE lead_id IS NOT NULL GROUP BY lead_id").fetchall()
        return {int(r["lead_id"]): int(r["n"]) for r in rows}

    def chat_sessions(self, *, with_lead: Optional[bool] = None, query: str = "", limit: int = 300) -> list[dict[str, Any]]:
        """One row per conversation, newest first. `query` matches the text of any message, the session id or the lead number."""
        having = ""
        if with_lead is True:
            having = "HAVING MAX(lead_id) IS NOT NULL"
        elif with_lead is False:
            having = "HAVING MAX(lead_id) IS NULL"
        with self.session() as conn:
            rows = conn.execute(
                "SELECT session_id, COUNT(*) AS messages, MIN(created_at) AS started_at, MAX(created_at) AS last_at, "
                "MAX(lead_id) AS lead_id, MAX(id) AS last_id FROM chat_messages GROUP BY session_id "
                f"{having} ORDER BY MAX(id) DESC LIMIT 1000").fetchall()
            sessions = [dict(r) for r in rows]
            needle = query.strip().casefold()
            hits: Optional[set[str]] = None
            if needle:
                texts = conn.execute("SELECT session_id, content FROM chat_messages ORDER BY id DESC LIMIT 20000").fetchall()
                hits = {t["session_id"] for t in texts if needle in (t["content"] or "").casefold()}
            previews = {}
            for r in conn.execute("SELECT session_id, MIN(id) AS first_id FROM chat_messages WHERE role = 'user' GROUP BY session_id").fetchall():
                previews[r["session_id"]] = int(r["first_id"])
            first_text = {}
            if previews:
                ids = list(previews.values())
                for i in range(0, len(ids), 400):
                    chunk = ids[i:i + 400]
                    marks = ", ".join("?" for _ in chunk)
                    for r in conn.execute(f"SELECT id, content FROM chat_messages WHERE id IN ({marks})", chunk).fetchall():
                        first_text[int(r["id"])] = r["content"]
        out = []
        for item in sessions:
            sid = item["session_id"]
            if needle and not (sid.casefold().startswith(needle) or (hits and sid in hits)
                               or (item["lead_id"] is not None and needle.lstrip("#") == str(item["lead_id"]))):
                continue
            item["preview"] = (first_text.get(previews.get(sid, -1)) or "")[:140]
            out.append(item)
            if len(out) >= limit:
                break
        return out

    def session_chat(self, session_id: str) -> list[dict[str, Any]]:
        with self.session() as conn:
            rows = conn.execute("SELECT * FROM chat_messages WHERE session_id = ? ORDER BY id", (session_id,)).fetchall()
        return [self._chat_row(r) for r in rows]

    def delete_chat_session(self, session_id: str) -> int:
        with self.session() as conn:
            return conn.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,)).rowcount

    def delete_lead(self, lead_id: int) -> bool:
        with self.session() as conn:
            conn.execute("DELETE FROM lead_documents WHERE lead_id = ?", (lead_id,))   # explicit: do not rely on FK cascade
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
