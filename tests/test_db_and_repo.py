"""Audit MAJ-08/09/15/16 + MIN-02/03: DB lifecycle and repository hygiene."""

import sqlite3
import subprocess
from pathlib import Path

import pytest

from catalog import build_catalog
from db import SCHEMA_VERSION, Database

ROOT = Path(__file__).resolve().parent.parent


def test_migrations_wal_and_pragmas(tmp_path):
    db = Database(tmp_path / "x.db")
    assert db.migrate() == SCHEMA_VERSION == 4
    assert db.migrate() == 4                                          # idempotent
    conn = db.connect()
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    conn.close()


def test_seed_never_wipes_existing_catalog(tmp_path):
    db = Database(tmp_path / "x.db")
    db.migrate()
    catalog = build_catalog()
    assert db.seed_hotels(catalog) == 50
    with db.session() as conn:
        conn.execute("UPDATE hotels SET name = 'EDITED BY MANAGER' WHERE hotel_id = 'htl-001'")
    assert db.seed_hotels(catalog) == 0                               # non-empty: untouched
    with db.session() as conn:
        assert conn.execute("SELECT name FROM hotels WHERE hotel_id='htl-001'").fetchone()[0] == "EDITED BY MANAGER"


def test_seed_refreshes_photos_but_keeps_manager_edits(tmp_path):
    db = Database(tmp_path / "x.db")
    db.migrate()
    catalog = build_catalog()
    db.seed_hotels(catalog)
    with db.session() as conn:
        conn.execute("UPDATE hotels SET name = 'EDITED BY MANAGER' WHERE hotel_id = 'htl-001'")
        stale = db.load_hotels()[1].model_copy(update={"image_url": "https://example.invalid/old.jpg"})
        conn.execute("UPDATE hotels SET data = ? WHERE hotel_id = ?", (stale.model_dump_json(), stale.id))
    assert db.seed_hotels(catalog) == 0
    stored = {h.id: h for h in db.load_hotels()}
    assert stored[catalog[1].id].image_url == catalog[1].image_url      # old photo replaced with the code-owned one
    with db.session() as conn:
        assert conn.execute("SELECT name FROM hotels WHERE hotel_id='htl-001'").fetchone()[0] == "EDITED BY MANAGER"


def test_restart_keeps_leads_and_sessions(client_factory, tmp_path):
    first = client_factory()
    first.post("/api/agent/chat", json={"message": "Turkey for 7 nights", "lang": "en"})
    lead = first.post("/api/leads", json=dict(client_name="Test Guest", phone="+7 701 222 33 44", hotel_id="htl-001",
                                              nights=7, adults=2, check_in=__import__("tests.conftest", fromlist=["future"]).future().isoformat()))
    assert lead.status_code == 200
    first.__exit__(None, None, None)
    second = client_factory()                                         # same DB file, new process-like startup
    assert second.app.state.db.count_hotels() == 50
    assert second.app.state.db.get_lead(lead.json()["lead_id"]) is not None
    assert second.app.state.db.count_sessions() == 1


def test_concurrent_writes_do_not_lock(tmp_path):
    import threading

    from schemas import SessionState

    db = Database(tmp_path / "c.db")
    db.migrate()
    errors = []

    def work(i):
        try:
            for j in range(20):
                db.save_session(f"{i:02d}" + "x" * 41, SessionState(), 3600)
                db.get_session(f"{i:02d}" + "x" * 41)
        except Exception as exc:  # pragma: no cover - failure path
            errors.append(repr(exc))

    threads = [threading.Thread(target=work, args=(i,)) for i in range(40)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert errors == [] and db.count_sessions() == 40


def test_lifespan_creates_schema_and_catalog_only_once(settings):
    from fastapi.testclient import TestClient

    from main import create_app

    for _ in range(2):
        with TestClient(create_app(settings)) as c:
            assert c.get("/health").json()["hotels_total"] == 50
    conn = sqlite3.connect(settings.database_path)
    assert conn.execute("SELECT COUNT(*) FROM hotels").fetchone()[0] == 50
    conn.close()


# ── repository hygiene ───────────────────────────────────────────────────────
def _tracked_files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git not available")
    return [f for f in out.splitlines() if f]


def test_no_secrets_databases_archives_or_bytecode_are_tracked():
    for f in _tracked_files():
        assert not f.endswith((".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3", ".zip", ".pyc")), f
        assert "__pycache__" not in f and f != ".env", f
    assert ".env.example" in _tracked_files()


def test_gitignore_covers_runtime_artifacts():
    text = (ROOT / ".gitignore").read_text()
    for pattern in (".env", ".env.*", "!.env.example", "*.db", "*.db-wal", "*.db-shm", "*.sqlite*", "*.zip",
                    "__pycache__/", "*.py[cod]", ".venv/", "venv/", ".pytest_cache/"):
        assert pattern in text.splitlines(), pattern


def test_env_example_has_only_placeholders_and_required_keys():
    text = (ROOT / ".env.example").read_text()
    for key in ("APP_NAME", "ENVIRONMENT", "DATABASE_URL", "SESSION_SECRET_KEY", "OPENROUTER_API_KEY", "GEMINI_API_KEY",
                "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "KZT_PER_USD", "ALLOWED_ORIGINS"):
        assert f"\n{key}=" in "\n" + text, key
    assert "sk-" not in text and "AIza" not in text
    assert "OPENROUTER_API_KEY=\n" in text and "TELEGRAM_BOT_TOKEN=\n" in text


def test_old_brand_is_gone_from_the_repository():
    needle = "z" + "ari"  # assembled so this file does not match itself
    files = set(_tracked_files()) | {str(p.relative_to(ROOT)) for p in (ROOT / "tests").glob("*.py")}
    offenders = []
    for name in sorted(files):
        path = ROOT / name
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8").lower()
        except UnicodeDecodeError:
            continue
        if needle in text or needle in name.lower():
            offenders.append(name)
    assert offenders == [], offenders


def test_localstorage_keys_and_domain():
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "altolite_ai_lang" in js and "altolite_ai_session" in js and "altoliteai.com" in html


def test_no_overpromising_claims_remain():
    banned = ["live gds", "live confirmed", "guaranteed seats", "гарантированные тарифы", "affinity", "0% hidden", "zero commission"]
    for name in ("static/index.html", "static/app.js", "static/i18n.js", "catalog.py", "agents/messages.py"):
        text = (ROOT / name).read_text(encoding="utf-8").lower()
        for phrase in banned:
            assert phrase not in text, (name, phrase)
    assert "индикативный расчёт пакетной стоимости" in (ROOT / "static" / "i18n.js").read_text(encoding="utf-8")


def test_requirements_are_pinned():
    for line in (ROOT / "requirements.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            assert "==" in line, line
    assert "FROM python:3.11-slim" in (ROOT / "Dockerfile").read_text()
