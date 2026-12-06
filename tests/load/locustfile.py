"""Optional interactive load profile for an isolated simulation API."""

import os

from locust import HttpUser, between, task


class AutoGuardUser(HttpUser):
    wait_time = between(1, 2)

    @task
    def predict(self):
        token = os.getenv("AUTOGUARD_LOAD_PREDICTION_TOKEN")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        with self.client.post(
            "/predict",
            json={"speed": 0, "lat": 40, "lon": -83, "vehicle_id": "sim-locust"},
            headers=headers,
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                if response.json().get("geofence_valid") is not True:
                    response.failure("Unexpected prediction result")
