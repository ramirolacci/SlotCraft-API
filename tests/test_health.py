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
