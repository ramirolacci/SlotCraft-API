"""Idempotent demo seed script for SlotCraft API.

Creates a sample barbershop owner, client, business, services, and weekly availability
rules so you can immediately explore the booking engine in Swagger UI.

Usage:
    python scripts/seed_demo.py
"""

from datetime import time
from decimal import Decimal

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import AvailabilityRule, Business, Service, User, UserRole


def seed_demo() -> None:
    db = SessionLocal()
    try:
        owner = db.scalar(select(User).where(User.email == "carlos@barberia.com"))
        if owner is None:
            owner = User(
                email="carlos@barberia.com",
                full_name="Carlos Barber",
                hashed_password=hash_password("BarberPass123!"),
                role=UserRole.OWNER.value,
            )
            db.add(owner)

        client_user = db.scalar(select(User).where(User.email == "cliente@slotcraft.dev"))
        if client_user is None:
            client_user = User(
                email="cliente@slotcraft.dev",
                full_name="Juan Cliente",
                hashed_password=hash_password("ClientPass123!"),
                role=UserRole.CLIENT.value,
            )
            db.add(client_user)

        db.flush()

        business = db.scalar(select(Business).where(Business.slug == "barberia-don-carlos"))
        if business is None:
            business = Business(
                owner_id=owner.id,
                name="Barbería Don Carlos",
                slug="barberia-don-carlos",
                description="Barbería clásica y moderna con reserva online.",
                timezone="America/Argentina/Buenos_Aires",
                cancellation_notice_hours=2,
            )
            db.add(business)
            db.flush()

            services = [
                Service(
                    business_id=business.id,
                    name="Corte Clásico",
                    description="Corte con tijera y máquina + terminación a navaja.",
                    duration_minutes=30,
                    price=Decimal("12000.00"),
                    currency="ARS",
                ),
                Service(
                    business_id=business.id,
                    name="Corte + Barba",
                    description="Servicio completo con toalla caliente.",
                    duration_minutes=45,
                    price=Decimal("16500.00"),
                    currency="ARS",
                ),
                Service(
                    business_id=business.id,
                    name="Perfilado de Barba",
                    description="Diseño y perfilado de barba.",
                    duration_minutes=20,
                    price=Decimal("8000.00"),
                    currency="ARS",
                ),
            ]
            db.add_all(services)

            # Monday (0) through Saturday (5): 09:00 - 13:00 and 15:00 - 20:00
            rules: list[AvailabilityRule] = []
            for day in range(6):
                rules.append(
                    AvailabilityRule(
                        business_id=business.id,
                        day_of_week=day,
                        start_time=time(9, 0),
                        end_time=time(13, 0),
                        slot_interval_minutes=30,
                    )
                )
                rules.append(
                    AvailabilityRule(
                        business_id=business.id,
                        day_of_week=day,
                        start_time=time(15, 0),
                        end_time=time(20, 0),
                        slot_interval_minutes=30,
                    )
                )
            db.add_all(rules)

        db.commit()
        print("Seed completed successfully.")
        print("  Owner login : carlos@barberia.com / BarberPass123!")
        print("  Client login: cliente@slotcraft.dev / ClientPass123!")
        print(f"  Business ID : {business.id} (slug: {business.slug})")
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo()
