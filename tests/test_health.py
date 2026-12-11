from fastapi.testclient import TestClient


def test_health_check_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "ok"
    assert payload["service"] == "SlotCraft API"
    assert payload["version"] == "0.1.0"
    assert payload["environment"] == "test"
    assert "timestamp_utc" in payload


def test_openapi_schema_is_accessible(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert schema["info"]["title"] == "SlotCraft API"
    assert "/api/v1/health" in schema["paths"]


def test_developer_portal_and_scalar_reference(client: TestClient) -> None:
    portal_resp = client.get("/")
    assert portal_resp.status_code == 200
    assert "text/html" in portal_resp.headers["content-type"]
    assert "SlotCraft API" in portal_resp.text
    assert "/reference" in portal_resp.text

    scalar_resp = client.get("/reference")
    assert scalar_resp.status_code == 200
    assert "text/html" in scalar_resp.headers["content-type"]
    assert "@scalar/api-reference" in scalar_resp.text
    assert "/openapi.json" in scalar_resp.text

    favicon_resp = client.get("/favicon.jpg")
    assert favicon_resp.status_code == 200
    assert "image/jpeg" in favicon_resp.headers["content-type"]
