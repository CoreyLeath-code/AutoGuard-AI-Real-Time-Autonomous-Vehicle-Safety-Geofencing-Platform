"""Single-host durable event journal for synthetic replay experiments."""

import sqlite3
from contextlib import closing
from pathlib import Path

from .events import TelemetryEvent


class EventConflictError(ValueError):
    """An event ID was reused with different content."""


class ReplayStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS telemetry "
                "(event_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )

    def persist(self, event: TelemetryEvent) -> bool:
        """Return True for new data; reject conflicting reuse of an event ID."""
        payload = event.model_dump_json()
        with closing(sqlite3.connect(self.path)) as conn, conn:
            result = conn.execute(
                "INSERT INTO telemetry (event_id, payload) VALUES (?, ?) "
                "ON CONFLICT(event_id) DO NOTHING",
                (str(event.event_id), payload),
            )
            if result.rowcount == 1:
                return True
            existing = conn.execute(
                "SELECT payload FROM telemetry WHERE event_id = ?",
                (str(event.event_id),),
            ).fetchone()
            if existing is None or existing[0] != payload:
                raise EventConflictError("Conflicting telemetry event ID")
            return False
