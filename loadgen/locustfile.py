"""Locust scenario for the mock API. Run headless, e.g.:
   locust -f loadgen/locustfile.py --headless -u 200 -r 200 -t 20s --host http://127.0.0.1:8080 --csv out/locust
Each simulated user issues ~RPS_PER_USER requests per second (constant throughput)."""
import os
from locust import HttpUser, task, constant_throughput

RPS_PER_USER = float(os.environ.get("RPS_PER_USER", "1"))


class ApiUser(HttpUser):
    wait_time = constant_throughput(RPS_PER_USER)

    @task
    def work(self):
        with self.client.get("/api/work", catch_response=True, name="/api/work") as r:
            if r.status_code != 200:
                r.failure(str(r.status_code))
