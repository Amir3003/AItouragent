"""Deployment artefacts: Dockerfile, entrypoint, docker-compose.yml, render.yaml, README."""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


def dockerfile_instructions():
    """Parse the Dockerfile into (INSTRUCTION, arguments) pairs, joining line continuations."""
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8").replace("\\\n", " ")
    return [(m.group(1).upper(), m.group(2).strip()) for line in text.splitlines()
            if (m := re.match(r"^([A-Za-z]+)\s+(.*)$", line.strip())) and not line.strip().startswith("#")]


def of(name):
    return [args for ins, args in dockerfile_instructions() if ins == name]


def test_dockerfile_is_a_production_python_311_slim_image():
    ins = dockerfile_instructions()
    assert of("FROM") == ["python:3.11-slim"] and ins[0][0] == "FROM"
    assert of("WORKDIR") == ["/app"]
    run = " ".join(of("RUN"))
    assert "appuser" in run and "useradd" in run and "mkdir -p /app/data" in run and "chown -R appuser:appuser /app/data" in run
    env = " ".join(of("ENV"))
    assert "ENVIRONMENT=production" in env and "DATABASE_URL=sqlite:////app/data/altolite_ai.db" in env
    assert "PYTHONUNBUFFERED=1" in env and "PIP_NO_CACHE_DIR=1" in env
    assert of("COPY")[0] == "requirements.txt ." and "pip install -r requirements.txt" in run   # dependency layer cached first


def test_dockerfile_command_uses_dynamic_port_and_a_single_worker():
    cmd = " ".join(of("CMD"))
    assert "uvicorn main:app --host 0.0.0.0 --port ${PORT:-7860}" in cmd
    assert "--workers" not in cmd and "gunicorn" not in cmd          # in-process limiter/locks: exactly one worker
    assert cmd.startswith('["sh", "-c"') and "exec uvicorn" in cmd    # shell form so ${PORT:-7860} expands; exec keeps signals


def test_dockerfile_healthcheck_hits_health_on_the_app_port():
    assert of("HEALTHCHECK") and "healthcheck.py" in of("HEALTHCHECK")[0]
    script = (ROOT / "healthcheck.py").read_text()
    assert '"/health"' in script or "/health" in script
    assert 'os.environ.get("PORT", "7860")' in script


def test_dockerfile_never_bakes_in_secrets_or_runtime_state():
    text = (ROOT / "Dockerfile").read_text()
    for banned in ("COPY .env", "ADD .env", "sk-", "TELEGRAM_BOT_TOKEN=", "OPENROUTER_API_KEY=", "SESSION_SECRET_KEY="):
        assert banned not in text
    ignore = (ROOT / ".dockerignore").read_text().splitlines()
    for entry in (".env", ".env.*", "!.env.example", "*.db", "data/", "__pycache__/", ".git", "tests/"):
        assert entry in ignore, entry


def test_runtime_files_referenced_by_the_image_exist_and_are_executable():
    for name in ("requirements.txt", "docker-entrypoint.sh", "healthcheck.py", "main.py", "static/index.html"):
        assert (ROOT / name).is_file(), name
    assert os.access(ROOT / "docker-entrypoint.sh", os.X_OK)
    assert "gunicorn" not in (ROOT / "requirements.txt").read_text()
    entry = of("ENTRYPOINT")[0]
    assert "docker-entrypoint.sh" in entry


def test_compose_file():
    cfg = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    svc = cfg["services"]["altolite-ai"]
    assert svc["build"]["dockerfile"] == "Dockerfile" and svc["build"]["context"] == "."
    assert svc["restart"] == "unless-stopped"
    assert svc["ports"] == ["${PORT:-8000}:8000"]
    assert svc["env_file"] == ".env"
    assert svc["volumes"] == ["./data:/app/data"]
    assert svc["environment"]["DATABASE_URL"] == "sqlite:////app/data/altolite_ai.db"
    assert svc["environment"]["PORT"] == "8000"                       # container port stays in sync with the mapping


@pytest.mark.skipif(shutil.which("docker") is None, reason="docker CLI not installed")
def test_compose_file_passes_docker_compose_config(tmp_path):
    work = tmp_path / "proj"
    work.mkdir()
    for name in ("docker-compose.yml", "Dockerfile", ".env.example"):
        shutil.copy(ROOT / name, work / name)
    shutil.copy(work / ".env.example", work / ".env")
    result = subprocess.run(["docker", "compose", "config"], cwd=work, capture_output=True, text=True)
    if "docker API" in result.stderr:
        pytest.skip("docker daemon not required but CLI unusable")
    assert result.returncode == 0, result.stderr
    assert "altolite-ai:" in result.stdout and "target: /app/data" in result.stdout


def test_render_blueprint():
    cfg = yaml.safe_load((ROOT / "render.yaml").read_text())
    (svc,) = cfg["services"]
    assert svc["type"] == "web" and svc["name"] == "altolite-ai" and svc["runtime"] == "docker"
    assert svc["dockerfilePath"] == "./Dockerfile" and svc["healthCheckPath"] == "/health"
    assert svc["disk"]["name"] == "altolite-ai-data" and svc["disk"]["mountPath"] == "/app/data" and svc["disk"]["sizeGB"] >= 1
    env = {e["key"]: e for e in svc["envVars"]}
    assert env["ENVIRONMENT"]["value"] == "production"
    assert env["DATABASE_URL"]["value"] == "sqlite:////app/data/altolite_ai.db"
    assert env["SESSION_SECRET_KEY"]["generateValue"] is True and "value" not in env["SESSION_SECRET_KEY"]
    for secret in ("OPENROUTER_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        assert env[secret]["sync"] is False and "value" not in env[secret]   # prompted in the dashboard, never committed


def test_render_free_blueprint_has_no_disk_and_the_same_runtime_settings():
    paid = yaml.safe_load((ROOT / "render.yaml").read_text())["services"][0]
    free = yaml.safe_load((ROOT / "render.free.yaml").read_text())["services"][0]
    assert free["plan"] == "free" and "disk" not in free          # free web services cannot mount disks
    for key in ("type", "name", "runtime", "dockerfilePath", "healthCheckPath"):
        assert free[key] == paid[key]
    assert {e["key"]: e for e in free["envVars"]} == {e["key"]: e for e in paid["envVars"]}
    assert "ephemeral" in (ROOT / "render.free.yaml").read_text()   # the trade-off is documented next to the config


def test_single_readme_documents_both_deploy_paths():
    assert not (ROOT / "README_DEPLOY.md").exists()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for needle in ("docker compose up -d --build", "Render", "Railway", "Dockerfile", "Трёхагентный",
                   "Pydantic v2", "SQLite", "WAL", "Telegram", "render.yaml", "/app/data", "SESSION_SECRET_KEY", "FORWARDED_ALLOW_IPS", "render.free.yaml",
                   "https://render.com/deploy?repo=https://github.com/Amir3003/AItouragent"):
        assert needle in readme, needle
    assert "gunicorn" not in readme.lower()


# ── entrypoint behaviour (runs the real shell script) ────────────────────────
def run_entrypoint(tmp_path, *command, **env):
    base = {"PATH": os.environ["PATH"], "DATA_DIR": str(tmp_path / "data"), "APP_USER": "no-such-user-xyz"}
    base.update(env)
    return subprocess.run([str(ROOT / "docker-entrypoint.sh"), *command], capture_output=True, text=True, env=base)


def test_entrypoint_uses_numeric_ids_so_group_names_do_not_matter():
    script = (ROOT / "docker-entrypoint.sh").read_text()
    assert 'APP_UID="$(id -u "$APP_USER")"' in script and 'APP_GID="$(id -g "$APP_USER")"' in script
    assert 'setpriv --reuid="$APP_UID" --regid="$APP_GID"' in script and 'chown "$APP_UID:$APP_GID"' in script


def test_entrypoint_syntax_is_valid():
    assert subprocess.run(["sh", "-n", str(ROOT / "docker-entrypoint.sh")]).returncode == 0


def test_entrypoint_generates_and_persists_a_session_secret(tmp_path):
    first = run_entrypoint(tmp_path, "sh", "-c", 'printf %s "$SESSION_SECRET_KEY"')
    assert first.returncode == 0 and re.fullmatch(r"[0-9a-f]{64}", first.stdout)
    secret_file = tmp_path / "data" / ".session_secret"
    assert secret_file.read_text().strip() == first.stdout and oct(secret_file.stat().st_mode & 0o777) == "0o600"
    assert "generated key" in first.stderr
    second = run_entrypoint(tmp_path, "sh", "-c", 'printf %s "$SESSION_SECRET_KEY"')
    assert second.stdout == first.stdout                              # restarts keep sessions valid


def test_entrypoint_treats_the_env_example_placeholder_as_missing(tmp_path):
    result = run_entrypoint(tmp_path, "sh", "-c", 'printf %s "$SESSION_SECRET_KEY"',
                            SESSION_SECRET_KEY="change-me-to-random-32-bytes-hex")
    assert re.fullmatch(r"[0-9a-f]{64}", result.stdout)


def test_entrypoint_keeps_an_explicit_secret_and_creates_no_file(tmp_path):
    result = run_entrypoint(tmp_path, "sh", "-c", 'printf %s "$SESSION_SECRET_KEY"', SESSION_SECRET_KEY="x" * 40)
    assert result.stdout == "x" * 40 and not (tmp_path / "data" / ".session_secret").exists()
    assert (tmp_path / "data").is_dir()


def test_entrypoint_passes_the_command_through_with_its_exit_code(tmp_path):
    result = run_entrypoint(tmp_path, "sh", "-c", "echo started; exit 3", SESSION_SECRET_KEY="y" * 40)
    assert result.returncode == 3 and result.stdout.strip() == "started"


# ── Hugging Face Spaces (Docker SDK) ─────────────────────────────────────────
def test_readme_starts_with_valid_hugging_face_frontmatter():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert text.startswith("---\n")
    block, _, rest = text[4:].partition("\n---\n")
    meta = yaml.safe_load(block)
    assert meta == {"title": "Altolite AI", "emoji": "✈️", "colorFrom": "blue", "colorTo": "indigo",
                    "sdk": "docker", "app_port": 7860, "pinned": False}
    assert rest.lstrip().startswith("# Altolite AI")


def test_container_defaults_to_port_7860_and_user_1000():
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert "EXPOSE 7860" in dockerfile and "--uid 1000" in dockerfile and "--gid 1000" in dockerfile
    assert "10001" not in dockerfile
    assert yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]["altolite-ai"]["environment"]["PORT"] == "8000"


def test_entrypoint_defaults_port_but_respects_platform_values(tmp_path):
    default = run_entrypoint(tmp_path, "sh", "-c", 'printf %s "$PORT"', SESSION_SECRET_KEY="z" * 40)
    assert default.stdout == "7860"
    render = run_entrypoint(tmp_path, "sh", "-c", 'printf %s "$PORT"', SESSION_SECRET_KEY="z" * 40, PORT="10000")
    assert render.stdout == "10000"


def test_default_openrouter_model_is_the_current_one(tmp_path):
    from tests.conftest import make_settings

    assert make_settings(tmp_path).openrouter_model == "google/gemini-2.5-flash-lite"
    assert "# OPENROUTER_MODEL=google/gemini-2.5-flash-lite" in (ROOT / ".env.example").read_text()
    assert "gemini-2.0-flash" not in (ROOT / "config.py").read_text()
