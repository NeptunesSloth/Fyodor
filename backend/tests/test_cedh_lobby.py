"""cEDH match mode, the lobby side: the flag, its pinned mulligan and clock, the start blocker, the refusals."""

from __future__ import annotations

from app.game.cedh import NEEDS_AUTOMATION, clock_refusal, take_back_refusal
from app.game.state import GameSettings, GameState
from app.game.turn_clock import ClockSettings
from app.multiplayer.lobby import LobbySettings
from tests.test_lobby import create_lobby, h, lobby_of


def room_of(client, gid):
    return client.app.state.services.hub.get(gid)


def post(client, gid, token, **body):
    return client.post(f"/api/games/{gid}/lobby/settings", json=body, headers=h(token))


def joined(client):
    gid, code, alice = create_lobby(client)
    bob = client.post("/api/join", json={"code": code, "name": "Bob"}).json()["token"]
    return gid, code, alice, bob


def test_turning_cedh_on_pins_the_mulligan_and_the_clock(client) -> None:
    gid, code, alice = create_lobby(client, mulligan_rule="boston_custom")
    bob = client.post("/api/join", json={"code": code, "name": "Bob"}).json()["token"]
    room = room_of(client, gid)
    for info in room.lobby_seats.values():
        info.ready = True
    assert post(client, gid, alice, cedh=True).status_code == 200
    lobby = room.lobby
    assert lobby.cedh is True
    assert lobby.mulligan_rule == "commander_london"
    assert lobby.mulligan_policy is None
    assert lobby.clock.on is True
    assert (lobby.clock.bank_seconds, lobby.clock.buffer_seconds, lobby.clock.at_zero) == (1500, 30, "act")
    assert room.lobby_seats and all(not i.ready for i in room.lobby_seats.values())
    assert bob


def test_pinned_while_on_and_free_after(client) -> None:
    gid, _, alice, _ = joined(client)
    post(client, gid, alice, cedh=True)
    assert post(client, gid, alice, mulligan_rule="london", clock={"on": False}).status_code == 200
    lobby = room_of(client, gid).lobby
    assert lobby.mulligan_rule == "commander_london" and lobby.clock.on
    post(client, gid, alice, cedh=False)
    assert post(client, gid, alice, mulligan_rule="london", clock={"on": False}).status_code == 200
    lobby = room_of(client, gid).lobby
    assert lobby.mulligan_rule == "london" and not lobby.clock.on


def test_cedh_clock_values_can_change_before_the_start(client) -> None:
    gid, _, alice, _ = joined(client)
    post(client, gid, alice, cedh=True)
    sent = {"on": True, "bank_seconds": 1200, "buffer_seconds": 20, "at_zero": "show"}
    assert post(client, gid, alice, clock=sent).status_code == 200
    clock = room_of(client, gid).lobby.clock
    assert (clock.on, clock.bank_seconds, clock.buffer_seconds, clock.at_zero) == (True, 1200, 20, "show")


def test_a_sandbox_lobby_is_never_cedh(client) -> None:
    gid, _, _ = create_lobby(client, format="sandbox", cedh=True)
    assert room_of(client, gid).lobby.cedh is False
    gid, _, alice, _ = joined(client)
    post(client, gid, alice, cedh=True)
    assert room_of(client, gid).lobby.cedh is True
    assert post(client, gid, alice, format="sandbox").status_code == 200
    assert room_of(client, gid).lobby.cedh is False


def test_only_the_host_sets_cedh(client) -> None:
    gid, _, _, bob = joined(client)
    assert post(client, gid, bob, cedh=True).status_code == 403


def test_cedh_is_a_strict_boolean(client) -> None:
    gid, _, alice, _ = joined(client)
    assert post(client, gid, alice, cedh="yes").status_code == 422
    assert post(client, gid, alice, cedh=1).status_code == 422
    assert room_of(client, gid).lobby.cedh is False
    res = client.post("/api/games", json={"mode": "lan", "lobby": True, "name": "Friday", "seats": 4,
                                          "players": [{"name": "Alice"}], "cedh": "yes"})
    assert res.status_code == 422, res.text


def test_the_lobby_view_and_preview_say_cedh(client) -> None:
    gid, _, alice, bob = joined(client)
    post(client, gid, alice, cedh=True)
    room = room_of(client, gid)
    assert lobby_of(client, gid, alice)["settings"]["cedh"] is True
    bob_view = lobby_of(client, gid, bob)
    assert bob_view["settings"]["cedh"] is True
    assert room.lobby_view("spectator")["settings"]["cedh"] is True
    assert bob_view["turn_preview"] == {"source": "d20_first", "order": ["p1", "p2"], "previous_winner": None}


def test_cedh_needs_automation_to_start(client) -> None:
    gid, _, alice, _ = joined(client)
    post(client, gid, alice, cedh=True, automation="off")
    assert NEEDS_AUTOMATION in room_of(client, gid).start_blockers()
    post(client, gid, alice, automation="full")
    assert NEEDS_AUTOMATION not in room_of(client, gid).start_blockers()


def test_old_records_load_casual() -> None:
    assert GameSettings.model_validate({}).cedh is False
    assert LobbySettings.model_validate({}).cedh is False


def test_take_back_and_clock_refusals() -> None:
    cedh = GameState.model_construct(settings=GameSettings(cedh=True))
    casual = GameState.model_construct(settings=GameSettings())
    base = ClockSettings(on=True)
    assert take_back_refusal(cedh) is not None and take_back_refusal(casual) is None
    assert clock_refusal(cedh, base, ClockSettings(on=False)) is not None
    assert clock_refusal(cedh, None, ClockSettings(on=False)) is not None
    assert clock_refusal(cedh, base, ClockSettings(on=True, bank_seconds=1200)) is not None
    assert clock_refusal(cedh, base, ClockSettings(on=True, buffer_seconds=20)) is not None
    assert clock_refusal(cedh, base, ClockSettings(on=True, at_zero="show")) is not None
    assert clock_refusal(cedh, base, ClockSettings(on=True, grace_seconds=300)) is None
    assert clock_refusal(cedh, None, ClockSettings(on=True)) is None
    assert clock_refusal(casual, base, ClockSettings(on=False)) is None
