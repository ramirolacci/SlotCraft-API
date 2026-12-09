from enum import StrEnum


class UserRole(StrEnum):
    OWNER = "owner"
    CLIENT = "client"
    ADMIN = "admin"


class AppointmentStatus(StrEnum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"
