"""cEDH match mode, the start: a d20 picks the first player at the start and at every rematch, the seating is kept, and the
match can be switched off between games."""

from __future__ import annotations

from app.api import night as night_api
from app.api.games import record_game_result
from app.game import cedh
from app.game.state import GameState
from app.game.turn_clock import TurnClock
from app.multiplayer import turn_clock_driver as driver
from tests.test_game_night_postgame import replay_matches
from tests.test_lobby import ALICE_DECK, BOB_DECK, create_lobby, h

NAMES = ("Bob", "Cat")


def scripted(values):
    it = iter(values)
    return lambda: next(it)


def room_of(client, gid):
    return client.app.state.services.hub.get(gid)


def notices(room) -> list[str]:
    return [p.t for e in room.session.notices for p in e.parts]


def seated(client, *, players: int = 2, **lobby) -> tuple[str, str, list[str]]:
    """A lobby with Alice, Bob (and Cat) seated, each with a deck and ready; not started."""
    gid, code, alice = create_lobby(client, **lobby)
    tokens = [alice] + [client.post("/api/join", json={"code": code, "name": name}).json()["token"] for name in NAMES[:players - 1]]
    for i, tok in enumerate(tokens):
        deck = ALICE_DECK if i == 0 else BOB_DECK
        assert client.post(f"/api/games/{gid}/lobby/deck", json={"text": deck}, headers=h(tok)).status_code == 200
        assert client.post(f"/api/games/{gid}/lobby/ready", json={"ready": True}, headers=h(tok)).status_code == 200
    return gid, alice, tokens


def cedh_table(client, monkeypatch=None, rolls: list[int] | None = None, *, players: int = 2) -> tuple[str, str, list[str]]:
    """A started cEDH match (automation Full): ``(gid, host_token, all_seat_tokens)``. ``rolls`` scripts the d20 (with
    ``monkeypatch``)."""
    if monkeypatch is not None and rolls is not None:
        monkeypatch.setattr("app.multiplayer.night.d20", scripted(rolls))
    gid, alice, tokens = seated(client, players=players, automation="full", cedh=True)
    res = client.post(f"/api/games/{gid}/lobby/start", json={"first_player": "random"}, headers=h(alice))
    assert res.status_code == 200, res.text
    return gid, alice, tokens


def test_start_rolls_and_keeps_the_seating(client, monkeypatch) -> None:
    gid, alice, _ = cedh_table(client, monkeypatch, [5, 17, 9], players=3)
    room = room_of(client, gid)
    state = room.session.state
    assert state.seat_order == ["p1", "p2", "p3"]
    assert [state.players[pid].name for pid in state.seat_order] == ["Alice", "Bob", "Cat"]
    assert state.turn.active_player == "p2"
    assert room.night.order_source == "d20"
    view = client.get(f"/api/games/{gid}/view", headers=h(alice)).json()
    assert view["game"]["night"]["rolls"] == [{"p1": 5, "p2": 17, "p3": 9}]
    said = notices(room)
    assert cedh.NOTICE in said and cedh.ORDER_NOTICE in said
    assert state.settings.cedh is True
    assert state.settings.mulligan is not None and state.settings.mulligan.id == "commander_london"
    assert room.game.clock is not None and room.game.clock.settings.on is True


def test_start_ties_reroll_and_seating_is_kept(client, monkeypatch) -> None:
    gid, _, _ = cedh_table(client, monkeypatch, [12, 12, 12, 3, 8, 1], players=3)
    room = room_of(client, gid)
    state = room.session.state
    assert state.seat_order == ["p1", "p2", "p3"]
    assert [state.players[pid].name for pid in state.seat_order] == ["Alice", "Bob", "Cat"]
    assert state.turn.active_player == "p2"
    assert room.night.rolls == [{"p1": 12, "p2": 12, "p3": 12}, {"p1": 3, "p2": 8, "p3": 1}]


def test_cedh_ignores_the_pod_rule_and_a_chosen_first_player(client, monkeypatch) -> None:
    monkeypatch.setattr("app.multiplayer.night.d20", scripted([2, 19]))
    gid, alice, _ = seated(client, automation="full", cedh=True, turn_order="pod")
    res = client.post(f"/api/games/{gid}/lobby/start", json={"first_player": 1}, headers=h(alice))
    assert res.status_code == 409 and res.json()["detail"] == cedh.D20_ONLY
    assert client.post(f"/api/games/{gid}/lobby/start", json={"first_player": "random"}, headers=h(alice)).status_code == 200
    state = room_of(client, gid).session.state
    assert [state.players[pid].name for pid in state.seat_order] == ["Alice", "Bob"]
    assert state.turn.active_player == "p2"


def test_cedh_start_refuses_unshuffled_libraries(client) -> None:
    gid, alice, _ = seated(client, automation="full", cedh=True)
    res = client.post(f"/api/games/{gid}/lobby/start", json={"shuffle": False, "force": True}, headers=h(alice))
    assert res.status_code == 409 and res.json()["detail"] == cedh.ALWAYS_SHUFFLES
    assert not room_of(client, gid).started


def test_cedh_start_refuses_automation_off_even_forced(client) -> None:
    gid, alice, _ = seated(client, automation="off", cedh=True)
    res = client.post(f"/api/games/{gid}/lobby/start", json={"force": True}, headers=h(alice))
    assert res.status_code == 409 and res.json()["detail"] == cedh.NEEDS_AUTOMATION
    assert not room_of(client, gid).started


def test_rematch_rolls_again_with_fresh_banks(client, monkeypatch) -> None:
    gid, _, _ = cedh_table(client, monkeypatch, [20, 1, 2], players=3)
    services = client.app.state.services
    room = room_of(client, gid)
    assert room.session.state.turn.active_player == "p1"
    old_clock = room.game.clock
    assert old_clock is not None
    old_clock.banks.update({"p1": 12.0, "p3": 300.0})
    record_game_result(services, room, "single", ["p1"])
    room.session.state.players["p2"].left = True  # Bob left: the rematch is Alice and Cat
    monkeypatch.setattr("app.multiplayer.night.d20", scripted([4, 15]))
    night_api.rematch(services, room)
    state = room.session.state
    assert [state.players[pid].name for pid in state.seat_order] == ["Alice", "Cat"]
    assert state.turn.active_player == "p2"  # Cat rolled higher
    night = room.night
    assert night.previous_winner is None and night.order_source == "d20"
    assert night.rolls == [{"p1": 4, "p2": 15}]
    fresh = room.game.clock
    assert isinstance(fresh, TurnClock) and fresh is not old_clock
    assert fresh.settings == old_clock.settings and fresh.settings.on
    assert all(fresh.bank(pid, driver.now()) == fresh.settings.bank_seconds for pid in state.seat_order)
    assert state.settings.cedh is True
    said = notices(room)
    assert cedh.NOTICE in said and cedh.ORDER_NOTICE in said


def test_cedh_off_between_games_starts_casual(client, monkeypatch) -> None:
    gid, alice, tokens = cedh_table(client, monkeypatch, [9, 3])
    services = client.app.state.services
    room = room_of(client, gid)
    night_api.to_lobby(services, room)
    assert client.post(f"/api/games/{gid}/lobby/settings", json={"cedh": False}, headers=h(alice)).status_code == 200
    for tok in tokens:
        client.post(f"/api/games/{gid}/lobby/ready", json={"ready": True}, headers=h(tok))
    res = client.post(f"/api/games/{gid}/lobby/start", json={"first_player": "random"}, headers=h(alice))
    assert res.status_code == 200, res.text
    state = room.session.state
    assert state.settings.cedh is False
    assert state.settings.mulligan is not None and state.settings.mulligan.id == "commander_london"
    act = client.post(f"/api/games/{gid}/actions", json={"action": {"type": "set_life", "player": "p1", "value": 33}},
                      headers=h(alice))
    assert act.status_code == 200, act.text
    undo = client.post(f"/api/games/{gid}/undo", json={}, headers=h(alice))
    assert undo.status_code == 200, undo.text


def test_lobby_after_a_restart_keeps_cedh(client, monkeypatch) -> None:
    gid, _, _ = cedh_table(client, monkeypatch, [9, 3])
    room = room_of(client, gid)
    room.lobby = None  # as after a restart during the game
    night_api.to_lobby(client.app.state.services, room)
    assert room.lobby is not None and room.lobby.cedh is True


def test_cedh_game_round_trips(client, monkeypatch) -> None:
    gid, _, _ = cedh_table(client, monkeypatch, [9, 3])
    services = client.app.state.services
    session = room_of(client, gid).session
    replay_matches(session)
    dumped = session.state.model_dump(mode="json")
    assert GameState.model_validate(dumped).model_dump(mode="json") == dumped
    saved = services.saves.save(session.state, session.history, name="x")
    loaded, _ = services.saves.load(saved["id"])
    assert loaded.settings.cedh is True
