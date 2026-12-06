"""PostgreSQL backend: URL handling and SQL translation always run; the database tests need TEST_POSTGRES_URL."""

from __future__ import annotations

import os
import threading

import pytest
from fastapi.testclient import TestClient

import db as dbmod
from config import Settings
from db import PG_MIGRATIONS, SCHEMA_VERSION, Database, is_postgres_url
from main import create_app
from tests.conftest import _postgres_url_for, future, make_settings

PASSWORD = "s3cret-manager-pass"
URL = "postgresql://user:pw@ep-x-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"

needs_pg = pytest.mark.skipif(not os.environ.get("TEST_POSTGRES_URL"), reason="set TEST_POSTGRES_URL to run against PostgreSQL")


# ── no database needed ───────────────────────────────────────────────────────
@pytest.mark.parametrize("target,expected", [("postgresql://u@h/db", True), ("postgres://u@h/db", True),
                                              ("sqlite:///x.db", False), ("/tmp/x.db", False)])
def test_url_detection(target, expected):
    assert is_postgres_url(target) is expected


def test_settings_pick_the_backend_from_database_url():
    pg = Settings(_env_file=None, database_url=URL, session_secret_key="t" * 48)
    assert pg.uses_postgres and pg.database_target == URL
    lite = Settings(_env_file=None, database_url="sqlite:///./x.db", session_secret_key="t" * 48)
    assert not lite.uses_postgres and str(lite.database_target).endswith("x.db")
    with pytest.raises(ValueError):
        _ = pg.database_path                                          # the SQLite path is not defined for a PostgreSQL URL


def test_database_object_does_not_connect_or_leak_the_password():
    db = Database(URL)                                               # lazy: nothing is opened until first use
    assert db.postgres and db.backend == "postgres" and db._pool is None
    assert "pw" not in repr(db.__dict__.get("path")) and db.path is None
    assert Database("/tmp/some.db").backend == "sqlite"


def test_placeholder_translation_and_every_migration_is_present():
    assert dbmod._to_pg("SELECT * FROM t WHERE a = ? AND b LIKE '50%' LIMIT ?") == "SELECT * FROM t WHERE a = %s AND b LIKE '50%%' LIMIT %s"
    assert len(PG_MIGRATIONS) == SCHEMA_VERSION == len(dbmod.MIGRATIONS)
    for column in ("manager_note", "updated_at", "has_valid_passports", "lead_grade", "passport_notes"):
        assert any(column in script for script in PG_MIGRATIONS) or any(c == column for c, _ in dbmod.LEAD_CRM_COLUMNS)
    assert "app_settings" in PG_MIGRATIONS[3]


def test_connections_never_look_for_a_client_certificate_in_home():
    kwargs = dbmod.pg_connect_kwargs()
    assert kwargs["sslcertmode"] == "disable" and kwargs["prepare_threshold"] is None and kwargs["connect_timeout"] <= 10


def test_pg_row_reads_by_name_position_and_keys():
    row = dbmod._PgRow([("id", 7), ("name", "x")])
    assert row["id"] == 7 and row[0] == 7 and row[1] == "x" and list(row.keys()) == ["id", "name"] and dict(row) == {"id": 7, "name": "x"}


def test_requirements_pin_the_postgres_driver():
    from pathlib import Path

    text = (Path(__file__).resolve().parent.parent / "requirements.txt").read_text()
    assert "psycopg[binary]==" in text and "psycopg-pool==" in text


# ── real PostgreSQL ──────────────────────────────────────────────────────────
@pytest.fixture
def pg_url(tmp_path):
    return _postgres_url_for(tmp_path)


def make_lead(client, **over):
    body = dict(client_name="Aliya Nurova", phone="8 701 999 88 77", hotel_id="htl-011", nights=7, adults=2,
                check_in=future().isoformat(), meal_plan="BB", has_valid_passports=True, privacy_consent=True)
    body.update(over)
    r = client.post("/api/leads", json=body)
    assert r.status_code == 200, r.text
    return r.json()["lead_id"]


@needs_pg
def test_migrate_is_idempotent_and_records_the_version(pg_url):
    db = Database(pg_url)
    try:
        assert db.migrate() == SCHEMA_VERSION and db.migrate() == SCHEMA_VERSION
        with db.session() as conn:
            assert conn.execute("SELECT version FROM schema_version WHERE id = 1").fetchone()["version"] == SCHEMA_VERSION
            tables = {r["table_name"] for r in conn.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()")}
        assert {"hotels", "sessions", "leads", "app_settings", "schema_version"} <= tables
    finally:
        db.close()


@needs_pg
def test_old_schema_gets_crm_columns_without_losing_leads(pg_url):
    db = Database(pg_url)
    try:
        with db.session() as conn:                                    # a database that stopped at v3 (no CRM columns)
            conn.execute("CREATE TABLE schema_version (id INTEGER PRIMARY KEY, version INTEGER NOT NULL)")
            for script in PG_MIGRATIONS[:3]:
                conn.execute(script)
            conn.execute("INSERT INTO schema_version (id, version) VALUES (1, 3)")
            conn.execute("""INSERT INTO leads (created_ts, client_name, phone, phone_digits, hotel_id, hotel_name,
                destination, departure_city, check_in, check_out, nights, adults, children, children_ages, meal_plan,
                room_id, room_name, flight_info, hotel_price_kzt, meal_price_kzt, flight_price_kzt, total_price_kzt,
                total_price_usd, status) VALUES (1, 'Old Client', '+7 701', '7701', 'h', 'H', 'D', 'Astana',
                '2027-01-01', '2027-01-08', 7, 2, 0, '[]', 'BB', 'r', 'R', 'f', 1, 1, 1, 3, 1, 'booked')""")
        assert db.migrate() == SCHEMA_VERSION
        lead = db.list_leads()[0]
        assert lead["client_name"] == "Old Client" and lead["status"] == "booked"
        assert lead["manager_note"] == "" and lead["updated_at"] is None
        assert lead["created_at"] and len(lead["created_at"]) == 19   # 'YYYY-MM-DD HH:MM:SS', like SQLite
    finally:
        db.close()


@needs_pg
def test_leads_roundtrip_stats_and_ordering(pg_url):
    db = Database(pg_url)
    try:
        db.migrate()
        base = dict(created_ts=1, client_name="A", phone="+7 701", phone_digits="7701", hotel_id="h", hotel_name="H",
                    destination="D", departure_city="Astana", check_in="2027-01-01", check_out="2027-01-08", nights=7,
                    adults=2, children=1, children_ages=[5], meal_plan="BB", room_id="r", room_name="R", flight_info="f",
                    hotel_price_kzt=1, meal_price_kzt=1, flight_price_kzt=1, total_price_kzt=3_000_000_000, total_price_usd=1,
                    comment=None, session_id=None, has_valid_passports=True, passport_notes=None, lead_grade="hot")
        ids = [db.insert_lead({**base, "has_valid_passports": v}) for v in (True, False, None)]
        assert ids == sorted(set(ids)) and all(isinstance(i, int) for i in ids)
        leads = {lead["id"]: lead for lead in db.list_leads()}
        assert [leads[i]["has_valid_passports"] for i in ids] == [True, False, None]
        assert leads[ids[0]]["children_ages"] == [5] and leads[ids[0]]["total_price_kzt"] == 3_000_000_000   # > int32
        db.update_lead(ids[1], status="rejected", manager_note="ждём паспорт 📄")
        stats = db.lead_stats()
        assert stats["total"] == 3 and stats["new_count"] == 2 and stats["rejected_count"] == 1
        assert stats["hot_count"] == 2 and stats["total_budget_kzt"] == 6_000_000_000
        assert db.get_lead(ids[1])["manager_note"] == "ждём паспорт 📄" and db.get_lead(ids[1])["updated_at"]
        assert db.delete_lead(ids[2]) and not db.delete_lead(ids[2]) and db.find_recent_duplicate_lead("7701", "h", "2027-01-01", 0)
    finally:
        db.close()


@needs_pg
def test_concurrent_writers_get_unique_ids(pg_url):
    db = Database(pg_url)
    try:
        db.migrate()
        errors = []

        def worker(n):
            try:
                for i in range(5):
                    db.save_session(f"s{n}-{i}", __import__("schemas").SessionState(), 600)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(12)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert errors == [] and db.count_sessions() == 60
    finally:
        db.close()


@needs_pg
def test_crm_data_survives_an_app_restart(tmp_path):
    """The whole point: leads, status, manager note, exchange rates and hotel prices outlive a redeploy."""
    settings = make_settings(tmp_path, admin_password=PASSWORD)
    assert settings.uses_postgres
    with TestClient(create_app(settings)) as c:
        assert c.post("/api/admin/login", json={"password": PASSWORD}).status_code == 200
        lead_id = make_lead(c)
        assert c.patch(f"/api/admin/leads/{lead_id}", json={"status": "in_progress", "manager_note": "Позвонить завтра"}).status_code == 200
        assert c.patch("/api/admin/settings", json={"usd_kzt": 640, "eur_kzt": 700}).status_code == 200
        assert c.patch("/api/admin/hotels/htl-011", json={"price_night_usd": 321}).status_code == 200
    import pricing_engine as pe

    pe.set_rates(None, None)                                         # a fresh process knows nothing but the database
    with TestClient(create_app(settings)) as c:
        assert c.post("/api/admin/login", json={"password": PASSWORD}).status_code == 200
        data = c.get("/api/admin/leads").json()
        assert [(x["id"], x["status"], x["manager_note"]) for x in data["leads"]] == [(lead_id, "in_progress", "Позвонить завтра")]
        assert data["stats"]["in_progress_count"] == 1
        rates = c.get("/api/admin/settings").json()
        assert rates["usd_kzt"] == 640 and rates["eur_kzt"] == 700
        hotel = next(h for h in c.get("/api/admin/hotels").json()["hotels"] if h["id"] == "htl-011")
        assert hotel["price_night_usd"] == 321
        assert c.get("/health").json()["hotels_total"] == 100          # the catalog is not re-seeded over the edits
