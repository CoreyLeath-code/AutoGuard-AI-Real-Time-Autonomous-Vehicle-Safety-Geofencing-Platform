"""Explicitly started producer for synthetic telemetry."""

import os
import time
from typing import Any

from .events import TOPIC, TelemetryEvent, synthetic_event


def publish(producer: Any, event: TelemetryEvent) -> None:
    """Wait for a broker acknowledgement; bound in-flight application work."""
    producer.send(
        TOPIC,
        key=event.vehicle_id.encode("utf-8"),
        value=event.model_dump_json().encode("utf-8"),
    ).get(timeout=15)


def simulate_sensor_stream() -> None:
    from kafka import KafkaProducer

    producer = KafkaProducer(
        bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
        acks="all",
        retries=3,
        max_in_flight_requests_per_connection=1,
        max_block_ms=10000,
    )
    try:
        while True:
            publish(producer, synthetic_event())
            time.sleep(1)
    finally:
        producer.close(timeout=15)


if __name__ == "__main__":
    simulate_sensor_stream()
