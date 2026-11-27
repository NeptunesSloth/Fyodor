"""cEDH match mode, no take-backs: at a cEDH table nobody undoes, redoes, undoes back to a point, asks the table to undo,
changes the undo setting or restarts the game, the host included (app/game/undo_rights.py, app/game/cedh.py)."""

from __future__ import annotations

import re

import pytest

from app.game import cedh
from app.game.errors import ActionError
from tests.conftest import connect_game
from tests.test_cedh_start import cedh_table, room_of, seated
from tests.test_game_night_postgame import replay_matches
from tests.test_lobby import BOB_DECK, h
from tests.test_rules_wave110a_restart import _game as karn_game
from tests.wave110a_kit import act as kit_act
from tests.wave110a_kit import answer as kit_answer
from tests.wave110a_kit import open_repo

LIFE = {"type": "life", "player": "p1", "delta": -1}


def act(client, gid, token, action):
    return client.post(f"/api/games/{gid}/actions", json={"action": action}, headers=h(token))


def post(client, gid, path, token, body=None):
    return client.post(f"/api/games/{gid}/{path}", json=body or {}, headers=h(token))


def refused(res, message=cedh.NO_TAKE_BACKS) -> None:
    assert res.status_code == 409 and res.json()["detail"] == message, res.text


def played(client, **kw) -> tuple[str, str, list[str]]:
    """A cEDH table with one accepted action to take back."""
    gid, host, tokens = cedh_table(client, **kw)
    res = act(client, gid, host, LIFE)
    assert res.status_code == 200, res.text
    return gid, host, tokens


def test_undo_and_redo_are_refused_for_everyone(client) -> None:
    gid, host, tokens = played(client)
    room = room_of(client, gid)
    cursor = room.session.history.cursor
    refused(post(client, gid, "undo", tokens[1]))
    refused(post(client, gid, "undo", host))
    assert room.session.history.cursor == cursor
    room.session.state, _ = room.session.history.undo()  # (as replay_journal does: state and history stay together)
    refused(post(client, gid, "redo", host))
    assert room.session.history.cursor == cursor - 1
    replay_matches(room.session)


def test_socket_undo_is_refused(client) -> None:
    gid, host, _ = played(client)
    room = room_of(client, gid)
    before = room.session.state.model_dump(mode="json")
    with connect_game(client, gid, host) as ws:
        assert ws.receive_json()["type"] == "state"
        ws.send_json({"type": "undo", "id": 1})
        while (msg := ws.receive_json())["type"] == "state":
            pass
        assert msg == {"type": "error", "id": 1, "status": "REJECTED", "message": cedh.NO_TAKE_BACKS}
    assert room.session.state.model_dump(mode="json") == before


def test_undo_back_to_here_is_refused(client) -> None:
    gid, host, _ = played(client)
    room = room_of(client, gid)
    cursor = room.session.history.cursor
    refused(post(client, gid, "history/0/undo", host))
    with pytest.raises(ActionError, match=re.escape(cedh.NO_TAKE_BACKS)):
        room.session.undo_to("p1", 0, host=True)  # (the path /test/take-back uses)
    assert room.session.history.cursor == cursor


def test_requests_are_refused(client) -> None:
    gid, _, tokens = played(client)
    refused(post(client, gid, "undo-request", tokens[1], {"op": "request"}))
    assert room_of(client, gid).session.undo_request is None


def test_view_never_offers_to_ask(client) -> None:
    gid, host, tokens = cedh_table(client, players=3)
    # a roll: at a casual table everyone else's undo of it would ask the table first
    assert act(client, gid, host, {"type": "roll", "sides": 20}).status_code == 200
    for tok in tokens:
        game = client.get(f"/api/games/{gid}/view", headers=h(tok)).json()["game"]
        assert game["undo_ask"] is None
        assert game["settings"]["cedh"] is True


def test_configure_locks_the_undo_setting(client) -> None:
    gid, host, _ = cedh_table(client)
    refused(act(client, gid, host, {"type": "configure", "undo_policy": "host"}))
    room = room_of(client, gid)
    assert room.session.state.settings.undo_policy == "everyone"
    assert act(client, gid, host, {"type": "configure", "auto_untap": False}).status_code == 200
    assert room.session.state.settings.auto_untap is False
    replay_matches(room.session)


def test_configure_refuses_automation_off(client) -> None:
    gid, host, _ = cedh_table(client)
    room = room_of(client, gid)
    refused(act(client, gid, host, {"type": "configure", "automation": "off"}), cedh.NEEDS_AUTOMATION)
    assert room.session.state.settings.automation == "full"
    assert act(client, gid, host, {"type": "configure", "automation_paused": True}).status_code == 200
    assert act(client, gid, host, {"type": "configure", "automation": "assisted"}).status_code == 200
    assert room.session.state.settings.automation == "assisted"
    replay_matches(room.session)


def test_host_restart_is_refused(client) -> None:
    gid, host, _ = played(client)
    room = room_of(client, gid)
    cursor = room.session.history.cursor
    refused(act(client, gid, host, {"type": "restart_game", "draw": 7}))
    assert room.session.history.cursor == cursor


def test_casual_tables_are_unchanged(client) -> None:
    gid, host, tokens = seated(client, automation="full")
    assert post(client, gid, "lobby/start", host, {"first_player": "random"}).status_code == 200
    room = room_of(client, gid)
    assert room.session.state.settings.cedh is False
    assert act(client, gid, host, LIFE).status_code == 200
    assert post(client, gid, "undo", tokens[1]).status_code == 200
    assert post(client, gid, "redo", host).status_code == 200
    res = post(client, gid, "undo-request", tokens[1], {"op": "request"})
    assert res.status_code == 409 and res.json()["detail"] == "Nothing to ask: you can undo that yourself.", res.text
    assert post(client, gid, "history/0/undo", host).status_code == 200
    assert post(client, gid, "redo", host).status_code == 200
    assert act(client, gid, host, {"type": "configure", "undo_policy": "host"}).status_code == 200
    assert act(client, gid, host, {"type": "configure", "automation": "off"}).status_code == 200
    game = client.get(f"/api/games/{gid}/view", headers=h(tokens[1])).json()["game"]
    assert game["settings"]["cedh"] is False
    replay_matches(room.session)


@pytest.mark.parametrize("extra", [{"fresh": True}, {"first": "p1"}, {"first": "p2", "keep": [], "fresh": False}])
def test_host_restart_is_refused_whatever_its_fields(client, extra) -> None:
    gid, host, _ = played(client)
    room = room_of(client, gid)
    cursor = room.session.history.cursor
    refused(act(client, gid, host, {"type": "restart_game", "draw": 7, **extra}))
    assert room.session.history.cursor == cursor
    assert room.session.state.players["p1"].life == 39


RESET = {"type": "reset_deck", "player": "p2", "reset_life": True, "draw": 7}


def _hit_bob(client, gid, host) -> None:
    assert act(client, gid, host, {"type": "life", "player": "p2", "delta": -25}).status_code == 200


@pytest.mark.parametrize("extra", [{}, {"reset_life": False, "draw": 0}])
def test_reset_deck_is_refused_for_everyone(client, extra) -> None:
    """A seat's do-over (life back to the start, a fresh 7) is a take-back: refused for the seat and the host, whatever its fields."""
    gid, host, tokens = cedh_table(client)
    room = room_of(client, gid)
    _hit_bob(client, gid, host)
    hand = list(room.session.state.zones.get("p2:hand", []))
    cursor = room.session.history.cursor
    refused(act(client, gid, tokens[1], {**RESET, **extra}))
    refused(act(client, gid, host, {**RESET, **extra}))
    assert room.session.state.players["p2"].life == 15
    assert room.session.state.zones.get("p2:hand", []) == hand
    assert room.session.history.cursor == cursor


def test_load_deck_is_refused_for_everyone(client) -> None:
    gid, host, tokens = cedh_table(client)
    room = room_of(client, gid)
    _hit_bob(client, gid, host)
    refused(post(client, gid, "load-deck", tokens[1], {"text": BOB_DECK}))
    refused(post(client, gid, "load-deck", host, {"text": BOB_DECK}))
    assert room.session.state.players["p2"].life == 15


def test_reset_and_load_deck_still_work_at_a_casual_table(client) -> None:
    gid, host, tokens = seated(client, automation="full")
    assert post(client, gid, "lobby/start", host, {"first_player": "random"}).status_code == 200
    room = room_of(client, gid)
    _hit_bob(client, gid, host)
    assert act(client, gid, tokens[1], RESET).status_code == 200
    assert room.session.state.players["p2"].life == 40
    _hit_bob(client, gid, host)
    res = post(client, gid, "load-deck", tokens[1], {"text": BOB_DECK})
    assert res.status_code == 200, res.text
    assert room.session.state.players["p2"].life == 40


def _keep_all(client, gid, tokens) -> None:
    for token in tokens:
        assert act(client, gid, token, {"type": "mulligan_keep"}).status_code == 200
    state = room_of(client, gid).session.state
    assert state.pregame is not None and state.pregame.finished


def test_a_mid_match_mulligan_is_refused(client) -> None:
    """(security re-review) "New opening hand" after the opening hands are kept is a free redraw: refused, the host included."""
    gid, host, tokens = cedh_table(client)
    _keep_all(client, gid, tokens)
    state = room_of(client, gid).session.state
    hands = {pid: list(state.zones.get(f"{pid}:hand", [])) for pid in ("p1", "p2")}
    refused(act(client, gid, tokens[1], {"type": "mulligan"}))
    refused(act(client, gid, tokens[1], {"type": "mulligan", "draw": 20}))
    refused(act(client, gid, host, {"type": "mulligan"}))
    assert {pid: state.zones.get(f"{pid}:hand", []) for pid in ("p1", "p2")} == hands
    assert state.players["p2"].mulligans == 0


def test_another_seats_mulligan_is_refused_even_in_the_opening_hands(client) -> None:
    gid, host, tokens = cedh_table(client)
    state = room_of(client, gid).session.state
    alice = list(state.zones.get("p1:hand", []))
    refused(act(client, gid, tokens[1], {"type": "mulligan", "player": "p1", "draw": 0}))
    refused(act(client, gid, host, {"type": "mulligan", "player": "p2", "draw": 0}))
    assert state.zones.get("p1:hand", []) == alice
    _keep_all(client, gid, tokens)
    refused(act(client, gid, tokens[1], {"type": "mulligan", "player": "p1", "draw": 0}))
    assert state.zones.get("p1:hand", []) == alice


def test_the_london_mulligan_still_works_at_a_cedh_table(client) -> None:
    gid, host, tokens = cedh_table(client)
    state = room_of(client, gid).session.state
    res = act(client, gid, tokens[1], {"type": "mulligan_take"})
    assert res.status_code == 200, res.text
    assert state.pregame is not None and state.pregame.seats["p2"].mulligans == 1
    assert len(state.zones.get("p2:hand", [])) == 7


def test_a_casual_mid_game_mulligan_still_works(client) -> None:
    gid, host, tokens = seated(client, automation="full")
    assert post(client, gid, "lobby/start", host, {"first_player": "random"}).status_code == 200
    _keep_all(client, gid, tokens)
    res = act(client, gid, tokens[1], {"type": "mulligan"})
    assert res.status_code == 200, res.text
    assert room_of(client, gid).session.state.players["p2"].mulligans == 1


@pytest.fixture()
def oracle(settings):
    yield from open_repo(settings)


def test_karn_still_restarts_a_cedh_game(oracle) -> None:
    """727: the rules engine's own restart (Karn Liberated's -14) is not a take-back."""
    s, karn, _ = karn_game(oracle)
    s.state.settings.cedh = True  # (set on the live state only, so this table's history doesn't replay to it: no replay check here)
    with pytest.raises(ActionError, match=re.escape(cedh.NO_TAKE_BACKS)):
        s.perform("p1", {"type": "restart_game", "draw": 7, "first": "p1"}, host=True)  # a client's, with ``first``
    kit_act(s, "p2", type="activate_ability", card_id=karn.id, ability=2)
    kit_answer(s)
    assert s.state.turn.number == 1 and s.state.turn.active_player == "p2"
    assert all(s.state.players[pid].life == 40 for pid in ("p1", "p2", "p3")) and s.state.settings.cedh is True
