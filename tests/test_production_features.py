import uuid
from collections.abc import Generator
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.main import create_app
from app.models import (
    Appointment,
    AppointmentStatus,
    AvailabilityRule,
    Business,
    Service,
    User,
    UserRole,
)
from app.schemas.appointment import AppointmentCancelRequest
from app.services import appointment_service
from tests.test_booking_engine import _next_monday, _register_and_login, _setup_barbershop


def test_cancellation_notice_window_blocks_client_but_allows_owner(db_session: Session) -> None:
    owner = User(
        email="owner-notice@mail.com",
        full_name="Owner Notice",
        hashed_password="hash",
        role=UserRole.OWNER.value,
    )
    client_user = User(
        email="client-notice@mail.com",
        full_name="Client Notice",
        hashed_password="hash",
        role=UserRole.CLIENT.value,
    )
    db_session.add_all([owner, client_user])
    db_session.flush()

    business = Business(
        owner_id=owner.id,
        name="Barber Notice",
        slug="barber-notice",
        cancellation_notice_hours=4,
    )
    db_session.add(business)
    db_session.flush()

    service = Service(
        business_id=business.id,
        name="Corte",
        duration_minutes=30,
        price=Decimal("10000.00"),
    )
    rule = AvailabilityRule(
        business_id=business.id,
        day_of_week=0,
        start_time=time(9, 0),
        end_time=time(18, 0),
        slot_interval_minutes=30,
    )
    db_session.add_all([service, rule])
    db_session.flush()

    starts_at = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)
    appointment = Appointment(
        business_id=business.id,
        service_id=service.id,
        client_id=client_user.id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=30),
        status=AppointmentStatus.CONFIRMED.value,
    )
    db_session.add(appointment)
    db_session.commit()

    # 2 hours before start (< 4 hours notice) -> client is blocked
    now_inside_window = starts_at - timedelta(hours=2)
    try:
        appointment_service.cancel_appointment(
            db=db_session,
            appointment_id=appointment.id,
            user=client_user,
            payload=AppointmentCancelRequest(reason="Tarde"),
            now_utc=now_inside_window,
        )
        raise AssertionError("Expected HTTPException 400 for late client cancellation.")
    except Exception as exc:
        assert getattr(exc, "status_code", None) == 400

    # Same timestamp -> business owner CAN override and cancel
    cancelled = appointment_service.cancel_appointment(
        db=db_session,
        appointment_id=appointment.id,
        user=owner,
        payload=AppointmentCancelRequest(reason="Excepción del dueño"),
        now_utc=now_inside_window,
    )
    assert cancelled.status == AppointmentStatus.CANCELLED.value


def test_cross_tenant_and_cross_client_isolation(client: TestClient) -> None:
    ctx = _setup_barbershop(client)
    business_id = ctx["business"]["id"]  # type: ignore[index]
    service_id = ctx["service"]["id"]  # type: ignore[index]
    client_headers = ctx["client_headers"]  # type: ignore[assignment]
    client2_headers = ctx["client2_headers"]  # type: ignore[assignment]

    owner2_headers = _register_and_login(
        client,
        email="other-owner@barberia.com",
        full_name="Other Owner",
        role="owner",
    )

    # Owner 2 cannot update Owner 1's business or create services in it
    assert (
        client.patch(
            f"/api/v1/businesses/{business_id}",
            headers=owner2_headers,
            json={"name": "Hijacked"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/businesses/{business_id}/services",
            headers=owner2_headers,
            json={"name": "Evil", "duration_minutes": 30, "price": "100.00"},
        ).status_code
        == 403
    )
    assert (
        client.get(
            "/api/v1/appointments",
            headers=owner2_headers,
            params={"business_id": business_id},
        ).status_code
        == 403
    )

    # Client 1 books an appointment; Client 2 cannot view or cancel it
    target_monday = _next_monday()
    slots = client.get(
        f"/api/v1/businesses/{business_id}/slots",
        params={"service_id": service_id, "date": target_monday.isoformat()},
    ).json()["slots"]
    booking = client.post(
        f"/api/v1/businesses/{business_id}/appointments",
        headers=client_headers,
        json={"service_id": service_id, "starts_at": slots[0]["starts_at_local"]},
    ).json()

    assert (
        client.get(f"/api/v1/appointments/{booking['id']}", headers=client2_headers).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/appointments/{booking['id']}/cancel",
            headers=client2_headers,
        ).status_code
        == 403
    )


def test_business_search_and_pagination(client: TestClient) -> None:
    owner_headers = _register_and_login(
        client,
        email="multi@owner.com",
        full_name="Multi Owner",
        role="owner",
    )
    for name in ("Barbería Norte", "Barbería Sur", "Consultorio Dental"):
        resp = client.post("/api/v1/businesses", headers=owner_headers, json={"name": name})
        assert resp.status_code == 201

    barber_search = client.get("/api/v1/businesses", params={"search": "barberia"})
    assert barber_search.status_code == 200
    assert len(barber_search.json()) == 2

    page_1 = client.get("/api/v1/businesses", params={"limit": 2, "offset": 0}).json()
    page_2 = client.get("/api/v1/businesses", params={"limit": 2, "offset": 2}).json()
    assert len(page_1) == 2
    assert len(page_2) == 1
    assert page_2[0]["id"] not in {b["id"] for b in page_1}


def test_observability_headers_and_uniform_error_envelope(client: TestClient) -> None:
    custom_req_id = "req-portfolio-test-123"
    resp = client.get("/api/v1/health", headers={"X-Request-ID": custom_req_id})
    assert resp.status_code == 200
    assert resp.headers["X-Request-ID"] == custom_req_id
    assert float(resp.headers["X-Process-Time-Ms"]) >= 0.0

    # 404 returns uniform error structure with request_id
    not_found = client.get(
        f"/api/v1/businesses/{uuid.uuid4()}",
        headers={"X-Request-ID": "req-404-check"},
    )
    assert not_found.status_code == 404
    err = not_found.json()["error"]
    assert err["code"] == "NOT_FOUND"
    assert err["request_id"] == "req-404-check"
    assert isinstance(err["message"], str)

    # 422 returns VALIDATION_ERROR with field details
    bad_register = client.post(
        "/api/v1/auth/register",
        json={"email": "not-an-email", "full_name": "A", "password": "123"},
    )
    assert bad_register.status_code == 422
    val_err = bad_register.json()["error"]
    assert val_err["code"] == "VALIDATION_ERROR"
    assert len(val_err["details"]) >= 1
    assert val_err["request_id"] is not None


def test_sliding_window_rate_limiting(db_session: Session) -> None:
    limited_settings = Settings(
        app_name="SlotCraft API",
        app_version="0.1.0",
        environment="test",
        debug=False,
        database_url="sqlite:///:memory:",
        rate_limit_enabled=True,
        rate_limit_requests=3,
        rate_limit_window_seconds=60,
    )
    app = create_app(settings=limited_settings)
    app.dependency_overrides[get_settings] = lambda: limited_settings

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as limited_client:
        for expected_remaining in ("2", "1", "0"):
            ok_resp = limited_client.get("/api/v1/businesses")
            assert ok_resp.status_code == 200
            assert ok_resp.headers["X-RateLimit-Limit"] == "3"
            assert ok_resp.headers["X-RateLimit-Remaining"] == expected_remaining

        # 4th request exceeds window -> 429 Too Many Requests
        blocked = limited_client.get("/api/v1/businesses")
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) >= 1
        assert blocked.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"
        assert blocked.headers["X-Request-ID"] is not None

        # Health endpoint stays exempt from rate limiting
        health = limited_client.get("/api/v1/health")
        assert health.status_code == 200
