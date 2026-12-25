"""Pytest fixtures providing an isolated DB, encrypted storage dir, and TestClient."""
import os
from pathlib import Path
import tempfile

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

# Set isolated test environment BEFORE importing app modules
_TMP_DIR = Path(tempfile.mkdtemp(prefix="lablytics_test_"))
os.environ["APP_ENV"] = "testing"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DIR / 'test.db'}"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-for-pytest-suite-minimum-32-chars"
os.environ["ENCRYPTION_KEY"] = Fernet.generate_key().decode("utf-8")
os.environ["UPLOAD_STORAGE_DIR"] = str(_TMP_DIR / "encrypted_uploads")
os.environ["USE_CELERY"] = "false"
os.environ["SEED_ADMIN_EMAIL"] = "admin@lablytics.org"
os.environ["SEED_ADMIN_PASSWORD"] = "AdminPass123!"
os.environ["SEED_USER_EMAIL"] = ""
os.environ["SEED_USER_PASSWORD"] = ""

from app.core.config import get_settings  # noqa: E402
from app.core.encryption import reset_fernet_cache  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.seed import seed_roles_and_catalog, seed_users_from_env  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()
reset_fernet_cache()

SYNTHETIC_DIR = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "synthetic"


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        roles = seed_roles_and_catalog(db)
        seed_users_from_env(db, roles, include_demo_history=False)
    finally:
        db.close()
    yield


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def register_user(client):
    def _make(email: str = "user@lablytics.org", password: str = "UserPass123!", name: str = "Test User"):
        res = client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "full_name": name},
        )
        assert res.status_code == 201, res.text
        return res.json()

    return _make


@pytest.fixture()
def admin_token(client):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@lablytics.org", "password": "AdminPass123!"},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]
