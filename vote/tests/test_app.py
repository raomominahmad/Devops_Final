import json
import pytest

import app as vote_app


class FakeRedis:
    """Stands in for Redis so tests don't need a real Redis server."""
    def __init__(self):
        self.pushed = []

    def rpush(self, key, value):
        self.pushed.append((key, value))


@pytest.fixture
def fake_redis(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setattr(vote_app, "get_redis", lambda: fake)
    return fake


@pytest.fixture
def client():
    vote_app.app.config["TESTING"] = True
    with vote_app.app.test_client() as c:
        yield c


def test_default_options_are_cats_and_dogs():
    assert vote_app.option_a == "Cats"
    assert vote_app.option_b == "Dogs"


def test_home_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200


def test_home_page_shows_both_options(client):
    html = client.get("/").get_data(as_text=True)
    assert "Cats" in html
    assert "Dogs" in html


def test_new_visitor_gets_voter_id_cookie(client):
    response = client.get("/")
    assert "voter_id=" in response.headers.get("Set-Cookie", "")


def test_vote_is_pushed_to_redis(client, fake_redis):
    response = client.post("/", data={"vote": "a"})
    assert response.status_code == 200
    assert len(fake_redis.pushed) == 1
    key, value = fake_redis.pushed[0]
    assert key == "votes"
    assert json.loads(value)["vote"] == "a"


def test_existing_voter_id_is_reused(client, fake_redis):
    client.set_cookie("voter_id", "test-voter-123")
    client.post("/", data={"vote": "b"})
    _, value = fake_redis.pushed[0]
    data = json.loads(value)
    assert data["voter_id"] == "test-voter-123"
    assert data["vote"] == "b"


def test_get_request_does_not_record_a_vote(client, fake_redis):
    client.get("/")
    assert fake_redis.pushed == []
