"""Versioned telemetry for synthetic research data only."""

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field


TOPIC = "vehicle_telemetry_v1"


class TelemetryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    schema_version: Literal[1]
    event_id: UUID
    recorded_at: AwareDatetime
    vehicle_id: str = Field(pattern=r"^sim-[A-Za-z0-9_-]{1,64}$")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    speed_mps: float = Field(ge=0)
    eye_aspect_ratio: float = Field(ge=0, le=1)


def synthetic_event() -> TelemetryEvent:
    """Generate a synthetic sample, never collect live vehicle data."""
    return TelemetryEvent(
        schema_version=1,
        event_id=uuid4(),
        recorded_at=datetime.now(timezone.utc),
        vehicle_id="sim-demo",
        latitude=40.0,
        longitude=-83.0,
        speed_mps=10.0,
        eye_aspect_ratio=0.25,
    )
