from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient


def _register_and_login(
    client: TestClient,
    *,
    email: str,
    full_name: str,
    role: str,
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": "StrongPassword123!",
            "role": role,
        },
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _next_monday(tz_name: str = "America/Argentina/Buenos_Aires") -> date:
    today = datetime.now(ZoneInfo(tz_name)).date()
    days_ahead = (0 - today.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return today + timedelta(days=days_ahead)


def _setup_barbershop(client: TestClient) -> dict[str, object]:
    owner_headers = _register_and_login(
        client,
        email="carlos@barberia.com",
        full_name="Carlos Barber",
        role="owner",
    )
    client_headers = _register_and_login(
        client,
        email="juan@cliente.com",
        full_name="Juan Perez",
        role="client",
    )
    client2_headers = _register_and_login(
        client,
        email="lucas@cliente.com",
        full_name="Lucas Gomez",
        role="client",
    )

    biz_resp = client.post(
        "/api/v1/businesses",
        headers=owner_headers,
        json={
            "name": "Barbería Don Carlos",
            "timezone": "America/Argentina/Buenos_Aires",
            "cancellation_notice_hours": 2,
        },
    )
    assert biz_resp.status_code == 201
    business = biz_resp.json()
    assert business["slug"] == "barberia-don-carlos"

    svc_resp = client.post(
        f"/api/v1/businesses/{business['id']}/services",
        headers=owner_headers,
        json={
            "name": "Corte + Barba",
            "duration_minutes": 45,
            "price": "15000.00",
            "currency": "ARS",
        },
    )
    assert svc_resp.status_code == 201
    service = svc_resp.json()

    # Monday 09:00 - 12:00 local time, 30-min slot steps
    rule_resp = client.post(
        f"/api/v1/businesses/{business['id']}/availability",
        headers=owner_headers,
        json={
            "day_of_week": 0,
            "start_time": "09:00:00",
            "end_time": "12:00:00",
            "slot_interval_minutes": 30,
        },
    )
    assert rule_resp.status_code == 201

    return {
        "owner_headers": owner_headers,
        "client_headers": client_headers,
        "client2_headers": client2_headers,
        "business": business,
        "service": service,
    }


def test_full_booking_flow_and_overlap_prevention(client: TestClient) -> None:
    ctx = _setup_barbershop(client)
    business_id = ctx["business"]["id"]  # type: ignore[index]
    service_id = ctx["service"]["id"]  # type: ignore[index]
    client_headers = ctx["client_headers"]  # type: ignore[assignment]
    client2_headers = ctx["client2_headers"]  # type: ignore[assignment]

    target_monday = _next_monday()

    # 1. Query available slots for 45-min service inside 09:00-12:00 (30-min step)
    # Valid start times: 09:00, 09:30, 10:00, 10:30, 11:00 (11:30+45m=12:15 > 12:00) -> 5 slots
    slots_resp = client.get(
        f"/api/v1/businesses/{business_id}/slots",
        params={"service_id": service_id, "date": target_monday.isoformat()},
    )
    assert slots_resp.status_code == 200
    slots_payload = slots_resp.json()
    assert len(slots_payload["slots"]) == 5
    first_slot = slots_payload["slots"][0]
    assert first_slot["starts_at_local"].startswith(f"{target_monday.isoformat()}T09:00:00-03:00")
    assert first_slot["starts_at_utc"].startswith(f"{target_monday.isoformat()}T12:00:00")

    # 2. Client 1 books the 09:00-09:45 slot
    book_resp = client.post(
        f"/api/v1/businesses/{business_id}/appointments",
        headers=client_headers,
        json={
            "service_id": service_id,
            "starts_at": first_slot["starts_at_local"],
            "notes": "Degradé bajo",
        },
    )
    assert book_resp.status_code == 201
    appointment = book_resp.json()
    assert appointment["status"] == "confirmed"

    # 3. Client 2 tries to book 09:00 (exact overlap) -> 409 Conflict
    dup_resp = client.post(
        f"/api/v1/businesses/{business_id}/appointments",
        headers=client2_headers,
        json={
            "service_id": service_id,
            "starts_at": first_slot["starts_at_local"],
        },
    )
    assert dup_resp.status_code == 409

    # 4. Client 2 tries to book 09:30 (partial overlap with 09:00-09:45) -> 409 Conflict
    second_slot = slots_payload["slots"][1]
    partial_overlap = client.post(
        f"/api/v1/businesses/{business_id}/appointments",
        headers=client2_headers,
        json={
            "service_id": service_id,
            "starts_at": second_slot["starts_at_local"],
        },
    )
    assert partial_overlap.status_code == 409

    # 5. Re-querying available slots should now exclude both 09:00 and 09:30 -> 3 slots left
    slots_after = client.get(
        f"/api/v1/businesses/{business_id}/slots",
        params={"service_id": service_id, "date": target_monday.isoformat()},
    ).json()["slots"]
    assert len(slots_after) == 3
    assert slots_after[0]["starts_at_local"].startswith(f"{target_monday.isoformat()}T10:00:00")


def test_reschedule_and_cancel_frees_slot(client: TestClient) -> None:
    ctx = _setup_barbershop(client)
    business_id = ctx["business"]["id"]  # type: ignore[index]
    service_id = ctx["service"]["id"]  # type: ignore[index]
    client_headers = ctx["client_headers"]  # type: ignore[assignment]
    target_monday = _next_monday()

    slots = client.get(
        f"/api/v1/businesses/{business_id}/slots",
        params={"service_id": service_id, "date": target_monday.isoformat()},
    ).json()["slots"]

    # Book 09:00
    booking = client.post(
        f"/api/v1/businesses/{business_id}/appointments",
        headers=client_headers,
        json={"service_id": service_id, "starts_at": slots[0]["starts_at_local"]},
    ).json()

    # Reschedule to 10:30 (index 3)
    rescheduled = client.post(
        f"/api/v1/appointments/{booking['id']}/reschedule",
        headers=client_headers,
        json={"starts_at": slots[3]["starts_at_local"]},
    )
    assert rescheduled.status_code == 200
    assert rescheduled.json()["starts_at"].startswith(f"{target_monday.isoformat()}T13:30:00")

    # 09:00 should be available again
    slots_after_reschedule = client.get(
        f"/api/v1/businesses/{business_id}/slots",
        params={"service_id": service_id, "date": target_monday.isoformat()},
    ).json()["slots"]
    local_starts = [s["starts_at_local"] for s in slots_after_reschedule]
    assert any(s.startswith(f"{target_monday.isoformat()}T09:00:00") for s in local_starts)

    # Cancel appointment -> all 5 slots available again
    cancelled = client.post(
        f"/api/v1/appointments/{booking['id']}/cancel",
        headers=client_headers,
        json={"reason": "No puedo asistir"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["cancellation_reason"] == "No puedo asistir"

    slots_after_cancel = client.get(
        f"/api/v1/businesses/{business_id}/slots",
        params={"service_id": service_id, "date": target_monday.isoformat()},
    ).json()["slots"]
    assert len(slots_after_cancel) == 5


def test_rbac_and_validation_guards(client: TestClient) -> None:
    ctx = _setup_barbershop(client)
    business_id = ctx["business"]["id"]  # type: ignore[index]
    service_id = ctx["service"]["id"]  # type: ignore[index]
    client_headers = ctx["client_headers"]  # type: ignore[assignment]
    owner_headers = ctx["owner_headers"]  # type: ignore[assignment]

    # Client cannot create a business -> 403
    forbidden_biz = client.post(
        "/api/v1/businesses",
        headers=client_headers,
        json={"name": "Fake Barber"},
    )
    assert forbidden_biz.status_code == 403

    # Invalid IANA timezone -> 422
    bad_tz = client.post(
        "/api/v1/businesses",
        headers=owner_headers,
        json={"name": "Bad TZ", "timezone": "Mars/Olympus_Mons"},
    )
    assert bad_tz.status_code == 422

    # Naive datetime (no timezone) -> 422
    target_monday = _next_monday()
    naive_book = client.post(
        f"/api/v1/businesses/{business_id}/appointments",
        headers=client_headers,
        json={
            "service_id": service_id,
            "starts_at": f"{target_monday.isoformat()}T09:00:00",
        },
    )
    assert naive_book.status_code == 422

    # Booking outside business hours (15:00 local) -> 422
    outside_hours = client.post(
        f"/api/v1/businesses/{business_id}/appointments",
        headers=client_headers,
        json={
            "service_id": service_id,
            "starts_at": f"{target_monday.isoformat()}T15:00:00-03:00",
        },
    )
    assert outside_hours.status_code == 422

    # Overlapping availability rule on Monday -> 409
    overlap_rule = client.post(
        f"/api/v1/businesses/{business_id}/availability",
        headers=owner_headers,
        json={
            "day_of_week": 0,
            "start_time": "11:00:00",
            "end_time": "14:00:00",
            "slot_interval_minutes": 30,
        },
    )
    assert overlap_rule.status_code == 409
