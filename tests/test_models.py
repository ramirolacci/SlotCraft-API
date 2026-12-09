from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Appointment,
    AppointmentStatus,
    AvailabilityRule,
    Business,
    Service,
    User,
    UserRole,
)


def test_full_domain_relationships(db_session: Session) -> None:
    owner = User(
        email="owner@barberia.com",
        full_name="Carlos Barber",
        hashed_password="hashed-password",
        role=UserRole.OWNER.value,
    )
    client_user = User(
        email="cliente@mail.com",
        full_name="Juan Perez",
        hashed_password="hashed-password",
        role=UserRole.CLIENT.value,
    )
    db_session.add_all([owner, client_user])
    db_session.flush()

    business = Business(
        owner_id=owner.id,
        name="Barberia Don Carlos",
        slug="barberia-don-carlos",
        timezone="America/Argentina/Buenos_Aires",
    )
    db_session.add(business)
    db_session.flush()

    service = Service(
        business_id=business.id,
        name="Corte + Barba",
        duration_minutes=45,
        price=Decimal("15000.00"),
        currency="ARS",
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

    starts_at = datetime(2026, 12, 14, 13, 0, tzinfo=UTC)
    appointment = Appointment(
        business_id=business.id,
        service_id=service.id,
        client_id=client_user.id,
        starts_at=starts_at,
        ends_at=starts_at + timedelta(minutes=service.duration_minutes),
        status=AppointmentStatus.CONFIRMED.value,
    )
    db_session.add(appointment)
    db_session.commit()

    db_session.refresh(business)
    assert len(business.services) == 1
    assert business.services[0].price == Decimal("15000.00")
    assert len(business.availability_rules) == 1
    assert len(business.appointments) == 1
    assert business.appointments[0].client.email == "cliente@mail.com"


def test_appointment_rejects_end_before_start(db_session: Session) -> None:
    owner = User(
        email="owner2@barberia.com",
        full_name="Owner",
        hashed_password="hash",
        role=UserRole.OWNER.value,
    )
    client_user = User(
        email="client2@mail.com",
        full_name="Client",
        hashed_password="hash",
        role=UserRole.CLIENT.value,
    )
    db_session.add_all([owner, client_user])
    db_session.flush()

    business = Business(
        owner_id=owner.id,
        name="Studio",
        slug="studio-test",
    )
    db_session.add(business)
    db_session.flush()

    service = Service(
        business_id=business.id,
        name="Corte",
        duration_minutes=30,
        price=Decimal("10000.00"),
    )
    db_session.add(service)
    db_session.flush()

    now = datetime(2026, 12, 14, 15, 0, tzinfo=UTC)
    bad_appointment = Appointment(
        business_id=business.id,
        service_id=service.id,
        client_id=client_user.id,
        starts_at=now,
        ends_at=now - timedelta(minutes=15),
    )
    db_session.add(bad_appointment)

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_service_rejects_negative_price(db_session: Session) -> None:
    owner = User(
        email="owner3@barberia.com",
        full_name="Owner 3",
        hashed_password="hash",
        role=UserRole.OWNER.value,
    )
    db_session.add(owner)
    db_session.flush()

    business = Business(
        owner_id=owner.id,
        name="Studio 3",
        slug="studio-3",
    )
    db_session.add(business)
    db_session.flush()

    bad_service = Service(
        business_id=business.id,
        name="Invalid Service",
        duration_minutes=30,
        price=Decimal("-100.00"),
    )
    db_session.add(bad_service)

    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
