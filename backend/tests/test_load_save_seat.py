"""Loading a save as a LAN table seats the host in the host's own seat: never in another player's (their hand), never a 500 when
seat 1 is a bot, a target dummy or a player who left, and a refused seat leaves the running table alone."""

from __future__ import annotations

from tests.test_protocol_privacy import P1_DECK, P2_DECK


def lan_game(client, host_seat="p1"):
    a = client.post("/api/decks", json={"text": P1_DECK}).json()["id"]
    b = client.post("/api/decks", json={"text": P2_DECK}).json()["id"]
    return client.post("/api/games", json={"mode": "lan", "host_seat": host_seat, "players": [
        {"name": "Jonathan", "deck_id": a}, {"name": "Mike", "deck_id": b}]}).json()


def save(client, game):
    res = client.post(f"/api/games/{game['game']['id']}/save", json={"name": "s"}, headers={"X-Seat-Token": game["seat"]["token"]})
    assert res.status_code == 201
    return res.json()["id"]


def save_and_load(client, game, *, old_save=False):
    gid = game["game"]["id"]
    if old_save:  # (a save from before host_seat was recorded, and no running table that knows the host's seat)
        client.app.state.services.hub.get(gid).host_seat = None
    save_id = save(client, game)
    return client.post(f"/api/saves/{save_id}/load", json={"mode": "lan"})


def test_the_host_sitting_in_p2_gets_p2_back(client):
    game = lan_game(client, "p2")
    assert game["seat"]["player_id"] == "p2"
    res = save_and_load(client, game)
    assert res.status_code == 201
    assert res.json()["seat"]["player_id"] == "p2"


def test_an_old_save_whose_p1_is_the_test_opponent_seats_the_host_in_the_human_seat(client):
    game = lan_game(client)
    client.app.state.services.hub.get(game["game"]["id"]).session.state.players["p1"].bot = "simple"
    res = save_and_load(client, game, old_save=True)
    assert res.status_code == 201
    assert res.json()["seat"]["player_id"] == "p2"


def test_an_old_save_with_two_humans_seats_nobody(client):
    res = save_and_load(client, lan_game(client), old_save=True)
    assert res.status_code == 201
    assert "seat" not in res.json()


def test_a_refused_seat_is_a_409_and_the_running_table_stays(client):
    game = lan_game(client)
    gid = game["game"]["id"]
    room = client.app.state.services.hub.get(gid)
    p1 = room.session.state.players["p1"]
    p1.dummy = True
    save_id = save(client, game)
    p1.dummy = False  # (the running table: the host sits in p1; in the save, p1 is the target dummy)
    res = client.post(f"/api/saves/{save_id}/load", json={"mode": "lan"})
    assert res.status_code == 409
    assert client.app.state.services.hub.get(gid) is room and room.code
