"""Live, opt-in local monitoring smoke test."""

import os
import time

import pytest
import requests

pytestmark = pytest.mark.skipif(
    os.getenv("AUTOGUARD_STACK_TEST") != "1",
    reason="Local monitoring stack not requested",
)
TRACE_ID = "0123456789abcdef0123456789abcdef"


def wait_for(check):
    for _ in range(90):
        try:
            if check():
                return
        except (requests.RequestException, ValueError, KeyError):
            pass
        time.sleep(2)
    pytest.fail("Monitoring stack did not satisfy readiness contract")


def test_local_stack():
    api = "http://127.0.0.1:18000"
    prom = "http://127.0.0.1:19090"
    grafana = "http://127.0.0.1:13000"
    wait_for(lambda: requests.get(api + "/health/ready", timeout=3).ok)
    result = requests.post(
        api + "/predict",
        json={"lat": 40, "lon": -83, "vehicle_id": "sim-observability"},
        headers={"traceparent": f"00-{TRACE_ID}-0123456789abcdef-01"},
        timeout=5,
    )
    assert result.status_code == 200

    def scraped():
        response = requests.get(
            prom + "/api/v1/query",
            params={
                "query": 'autoguard_http_requests_total{route="predict",status_class="2xx"}'
            },
            timeout=3,
        )
        return any(
            float(row["value"][1]) >= 1 for row in response.json()["data"]["result"]
        )

    wait_for(scraped)
    wait_for(
        lambda: requests.get(
            grafana + "/api/dashboards/uid/autoguard-api-operations", timeout=3
        ).ok
    )
    datasource = requests.get(
        grafana + "/api/datasources/uid/autoguard-prometheus", timeout=3
    )
    assert datasource.status_code == 200
    assert datasource.json()["url"] == "http://prometheus:9090"
