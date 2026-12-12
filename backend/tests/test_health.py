import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    app = create_app(Settings(_env_file=None))
    return TestClient(app)


def test_health_returns_200_and_exact_body(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.text == '{"status":"ok"}'


def test_health_allows_configured_vite_origin(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_health_allows_loopback_vite_origin(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": "http://127.0.0.1:3000"})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://127.0.0.1:3000"


def test_health_rejects_unrelated_origin_from_cors(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Origin": "https://unrelated.example.com"})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_preflight_cors_headers(client: TestClient) -> None:
    allowed = client.options(
        "/api/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:3000"

    disallowed = client.options(
        "/api/health",
        headers={
            "Origin": "https://unrelated.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in disallowed.headers


def test_docs_endpoint_loads(client: TestClient) -> None:
    response = client.get("/docs")
    assert response.status_code == 200


def test_settings_reject_wildcard_cors() -> None:
    with pytest.raises(ValueError, match="Wildcard"):
        Settings(_env_file=None, cors_origins=["*"])


def test_health_usable_while_postgres_offline() -> None:
    offline_settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://recruiterai_app@127.0.0.1:59999/recruiterai",
    )
    offline_client = TestClient(create_app(offline_settings))
    response = offline_client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_settings_have_no_default_database_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("TEST_DATABASE_URL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.database_url is None
    assert settings.test_database_url is None
