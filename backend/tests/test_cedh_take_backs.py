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
from tests.test_lobby import h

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
