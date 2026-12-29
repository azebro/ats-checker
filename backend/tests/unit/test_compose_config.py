from __future__ import annotations

import json
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.parametrize("filename", ["docker-compose.dev.yml", "backend/docker-compose.yml"])
def test_local_api_uses_reload_without_azure(filename: str) -> None:
    config = yaml.safe_load((ROOT / filename).read_text())
    api = config["services"]["api"]
    assert api["entrypoint"] == ["uvicorn"]
    assert api["command"] == [
        "ats_checker.api.app:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--reload",
        "--reload-dir",
        "/app/src",
    ]
    assert "SQL_SERVER_FQDN" not in api["environment"]


def test_frontend_proxy_and_allowed_origins(monkeypatch: pytest.MonkeyPatch) -> None:
    from ats_checker.core.config import Settings

    config = yaml.safe_load((ROOT / "docker-compose.dev.yml").read_text())
    services = config["services"]
    assert services["frontend"]["environment"]["API_URL"] == "http://api:8000"
    origins = services["api"]["environment"]["ALLOWED_ORIGINS"]
    assert json.loads(origins) == ["http://localhost:3000"]
    monkeypatch.setenv("ALLOWED_ORIGINS", origins)
    assert Settings().allowed_origins == ["http://localhost:3000"]
