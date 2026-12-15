"""Locust scenario for the mock API. Run headless, e.g.:
   locust -f loadgen/locustfile.py --headless -u 200 -r 200 -t 20s --host http://127.0.0.1:8080 --csv out/locust

Lesson from the first GitHub run: with `constant_throughput(1)` every virtual user is phase-locked to the moment it was
spawned, so the server saw bursts instead of a smooth stream and shed 46 % of requests at the same *average* rate where
k6 and a Poisson generator saw ~10 %. Here each user (a) starts at a random phase and (b) waits an exponential time
(=> Poisson arrivals per user, superposition ≈ Poisson). See wiki: Load-Generator-Burstiness."""
import os
import random
from locust import HttpUser, task, events

RPS_PER_USER = float(os.environ.get("RPS_PER_USER", "1"))


class ApiUser(HttpUser):
    def wait_time(self):
        return random.expovariate(RPS_PER_USER)

    def on_start(self):
        import gevent
        gevent.sleep(random.uniform(0, 1.0 / RPS_PER_USER))

    @task
    def work(self):
        with self.client.get("/api/work", catch_response=True, name="/api/work") as r:
            if r.status_code != 200:
                r.failure(str(r.status_code))
