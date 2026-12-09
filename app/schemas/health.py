from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: Literal["ok"] = Field(description="Current operational status of the API.")
    database: Literal["ok", "error"] = Field(description="Database connectivity status.")
    service: str = Field(description="Application name.")
    version: str = Field(description="Current semantic version.")
    environment: str = Field(description="Active runtime environment.")
    timestamp_utc: datetime = Field(description="Server UTC timestamp in ISO-8601 format.")
