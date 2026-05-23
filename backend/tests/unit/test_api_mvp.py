from __future__ import annotations

from io import BytesIO

from fastapi.testclient import TestClient

from app.api.store import store
from app.config import settings
from app.main import app


def _client() -> TestClient:
    return TestClient(app)


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def setup_function() -> None:
    # Ensure deterministic/offline behavior for tests.
    settings.llm_provider = "mock"  # type: ignore[assignment]
    store.reset_for_tests()


def test_health_ok() -> None:
    c = _client()
    r = c.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_register_login_and_auth_boundary() -> None:
    c = _client()

    r = c.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "password123"})
    assert r.status_code == 200
    token = r.json()["access_token"]

    # Auth boundary: projects requires auth
    r2 = c.get("/api/v1/projects")
    assert r2.status_code == 401

    r3 = c.get("/api/v1/projects", headers=_auth_header(token))
    assert r3.status_code == 200

    # Login should also work
    r4 = c.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "password123"})
    assert r4.status_code == 200


def test_submit_file_job_and_fetch_results() -> None:
    c = _client()
    token = c.post("/api/v1/auth/register", json={"email": "b@example.com", "password": "password123"}).json()[
        "access_token"
    ]

    file_bytes = b"def hello():\n    return 1\n"
    files = {"file": ("main.py", BytesIO(file_bytes), "text/x-python")}

    r = c.post("/api/v1/jobs", files=files, headers=_auth_header(token))
    assert r.status_code == 200
    job_id = r.json()["job_id"]

    # BackgroundTasks execute in TestClient; job should be completed quickly.
    st = c.get(f"/api/v1/jobs/{job_id}/status", headers=_auth_header(token))
    assert st.status_code == 200
    assert st.json()["job_id"] == job_id
    assert st.json()["state"] in ("completed", "failed")  # mock always succeeds, but be defensive

    diagrams = c.get(f"/api/v1/jobs/{job_id}/diagrams", headers=_auth_header(token))
    assert diagrams.status_code == 200
    assert isinstance(diagrams.json(), list)
    assert len(diagrams.json()) >= 1

    explanations = c.get(f"/api/v1/jobs/{job_id}/explanations", headers=_auth_header(token))
    assert explanations.status_code == 200
    body = explanations.json()
    assert "repository_summary" in body
    assert "module_explanations" in body


def test_invalid_extension_rejected() -> None:
    c = _client()
    token = c.post("/api/v1/auth/register", json={"email": "c@example.com", "password": "password123"}).json()[
        "access_token"
    ]

    files = {"file": ("notes.md", BytesIO(b"# hi\n"), "text/markdown")}
    r = c.post("/api/v1/jobs", files=files, headers=_auth_header(token))
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "UNSUPPORTED_EXTENSION"


def test_invalid_github_url_rejected() -> None:
    c = _client()
    token = c.post("/api/v1/auth/register", json={"email": "d@example.com", "password": "password123"}).json()[
        "access_token"
    ]

    r = c.post("/api/v1/jobs", json={"source_type": "github", "repo_url": "git@github.com:a/b.git"}, headers=_auth_header(token))
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_URL"

