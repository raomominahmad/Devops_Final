"""Locust load test for the voting app.
Simulated users mostly view the vote page and sometimes cast a vote.
The StepLoad shape increases the number of users gradually."""
import random

from locust import FastHttpUser, LoadTestShape, between, task

FORM = {"Content-Type": "application/x-www-form-urlencoded"}


class Voter(FastHttpUser):
    wait_time = between(0.2, 0.8)   # short think time = heavier load

    @task(3)
    def view_vote_page(self):
        self.client.get("/", name="GET / (vote page)")

    @task(1)
    def cast_vote(self):
        self.client.post("/", data="vote=" + random.choice(["a", "b"]),
                         headers=FORM, name="POST / (cast vote)")


class StepLoad(LoadTestShape):
    # (end time in seconds, number of users, users started per second)
    stages = [
        (60, 20, 10),     # 0-1 min : normal load
        (180, 100, 10),   # 1-3 min : moderate
        (300, 200, 10),   # 3-5 min : high
        (420, 300, 10),   # 5-7 min : peak
        (480, 20, 20),    # 7-8 min : cool-down
    ]

    def tick(self):
        run_time = self.get_run_time()
        for end, users, spawn_rate in self.stages:
            if run_time < end:
                return users, spawn_rate
        return None   # stop the test after 8 minutes
