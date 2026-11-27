"""cEDH match mode, the locked clock: the host can't switch it off or change bank/buffer/at-zero mid-game; add time and
reconnect grace still work."""

from __future__ import annotations

from app.game import cedh
from app.multiplayer import turn_clock_driver as driver
from tests.test_cedh_start import cedh_table, notices, room_of
from tests.test_lobby import h
from tests.test_turn_clock_settings import started


def clock(client, gid, token, **body):
    return client.post(f"/api/games/{gid}/clock", json=body, headers=h(token))


def test_the_host_cannot_turn_a_cedh_clock_off_or_change_it(client) -> None:
    gid, alice, _ = cedh_table(client)
    room = room_of(client, gid)
    before = room.game.clock.settings.model_copy()
    said = notices(room)
    for change in ({"on": False}, {"bank_seconds": 900}, {"buffer_seconds": 60}, {"at_zero": "show"}):
        res = clock(client, gid, alice, op="settings", settings={**before.model_dump(), **change})
        assert res.status_code == 409, change
        assert cedh.CLOCK_LOCKED in res.text
    assert clock(client, gid, alice, op="settings", settings={"on": False}).status_code == 409
    assert room.game.clock.settings == before
    assert notices(room) == said


def test_reconnect_grace_add_time_and_grace_still_work(client, monkeypatch) -> None:
    monkeypatch.setattr(driver, "now", lambda: 1000.0)
    gid, alice, _ = cedh_table(client)
    room = room_of(client, gid)
    c = room.game.clock
    same = c.settings.model_dump()
    assert clock(client, gid, alice, op="settings", settings={**same, "grace_seconds": 300}).status_code == 200
    assert c.settings.grace_seconds == 300
    res = clock(client, gid, alice, op="add_time", player="p2", seconds=300)
    assert res.status_code == 200, res.text
    assert c.banks["p2"] == 1800.0
    c.sync({"p2": "x"}, {"p1"}, 990.0)  # p2 is waited on and away
    res = clock(client, gid, alice, op="grace", player="p2", seconds=60)
    assert res.status_code == 200, res.text
    assert "The host gave Bob 1:00 more to reconnect." in notices(room)


def test_a_casual_clock_still_turns_off(client) -> None:
    gid, alice, _ = started(client, clock={"on": True})
    assert clock(client, gid, alice, op="settings", settings={"on": False}).status_code == 200
