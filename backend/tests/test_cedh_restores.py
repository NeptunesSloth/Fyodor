"""cEDH match mode, no way back: at a cEDH table nobody restores a snapshot or a history step, saves by hand, takes a snapshot, loads a
save of the match (or any save over it) or restores a backup while it runs. Crash recovery still brings the match back, locked."""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from app.game import cedh
from app.game.state import GameState
from app.main import create_app
from app.storage.save_format import decode, encode
from tests.conftest import claim_host
from tests.test_cedh_start import cedh_table, room_of, seated
from tests.test_lobby import h
from tests.test_recovery import crash

LIFE = {"type": "life", "player": "p1", "delta": -1}


def act(client, gid, token, action=LIFE):
    res = client.post(f"/api/games/{gid}/actions", json={"action": action}, headers=h(token))
    assert res.status_code == 200, res.text
    return res


def refused(res) -> None:
    assert res.status_code == 409 and res.json()["detail"] == cedh.NO_TAKE_BACKS, res.text


def casual_table(client) -> tuple[str, str, list[str]]:
    gid, alice, tokens = seated(client, automation="full")
    res = client.post(f"/api/games/{gid}/lobby/start", json={"first_player": "random"}, headers=h(alice))
    assert res.status_code == 200, res.text
    return gid, alice, tokens


def put_snapshot(room) -> str:
    """A snapshot dict straight into the table's list (the take route is refused at a cEDH table)."""
    st = room.session.state
    snap = {"id": "snap1", "name": "Before", "seq": st.seq, "turn": st.turn.number, "created_at": time.time(), "by": "Alice",
            "state": st.model_dump(mode="json")}
    room.session.table_snapshots = [*room.session.table_snapshots, snap]
    return "snap1"


def test_snapshot_and_history_restores_are_refused(client) -> None:
    gid, host, _ = cedh_table(client)
    room = room_of(client, gid)
    snap = put_snapshot(room)
    act(client, gid, host)
    seq = room.session.state.seq
    refused(client.post(f"/api/games/{gid}/snapshots/{snap}/restore", headers=h(host)))
    refused(client.post(f"/api/games/{gid}/history/1/restore", headers=h(host)))
    assert room.session.state.seq == seq


def test_hand_save_and_snapshot_are_refused(client) -> None:
    gid, host, _ = cedh_table(client)
    room = room_of(client, gid)
    refused(client.post(f"/api/games/{gid}/save", json={"name": "Mine"}, headers=h(host)))
    refused(client.post(f"/api/games/{gid}/snapshots", json={"name": "Mine"}, headers=h(host)))
    assert room.session.table_snapshots == []
    saves = client.app.state.services.saves.list_all()
    assert all(s["autosave"] and s["game_id"] == gid for s in saves)


def test_loading_over_a_running_cedh_table_is_refused(client) -> None:
    gid, _, _ = cedh_table(client)
    services = client.app.state.services
    room = room_of(client, gid)
    session = room.session
    saved = services.saves.save(session.state, session.history, name="x")
    revision = room.revision
    refused(client.post(f"/api/saves/{saved['id']}/load", json={"mode": "local"}))
    assert services.hub.get(gid) is room and room.revision == revision
    # a casual save of the same game, loaded over the running match
    casual = GameState.model_validate(session.state.model_dump(mode="json"))
    casual.settings.cedh = False
    plain = services.saves.save(casual, None, name="casual")
    refused(client.post(f"/api/saves/{plain['id']}/load", json={"mode": "local"}))
    assert services.hub.get(gid) is room and room.revision == revision


def test_an_older_cedh_autosave_cannot_be_loaded_after_closing(client) -> None:
    gid, host, _ = cedh_table(client)
    services = client.app.state.services
    room = room_of(client, gid)
    for _ in range(2):
        act(client, gid, host)
        services.autosave(room)
    autosaves = [s for s in services.saves.list_all() if s["game_id"] == gid and s["autosave"]]
    assert len(autosaves) >= 2
    package = client.get(f"/api/saves/{autosaves[-1]['id']}/package")
    assert package.status_code == 200, package.text
    services.hub.close(gid)
    for s in autosaves:
        refused(client.post(f"/api/saves/{s['id']}/load", json={"mode": "local"}))
    imported = client.post("/api/packages/import", content=package.content, headers={"Content-Type": "application/zip"})
    assert imported.status_code == 201, imported.text
    refused(client.post(f"/api/saves/{imported.json()['save']['id']}/load", json={"mode": "local"}))
    assert services.hub.get(gid) is None
    # a casual save still loads
    other, alice, _ = casual_table(client)
    saved = client.post(f"/api/games/{other}/save", json={"name": "Casual"}, headers=h(alice))
    assert saved.status_code == 201, saved.text
    services.hub.close(other)
    assert client.post(f"/api/saves/{saved.json()['id']}/load", json={"mode": "local"}).status_code == 201


def test_backup_restores_are_refused_while_a_cedh_table_runs(client) -> None:
    gid, _, _ = cedh_table(client)
    made = client.post("/api/backups")
    assert made.status_code == 201, made.text
    name = made.json()["name"]
    for res in (client.post("/api/backups/restore", content=b"irrelevant"), client.post(f"/api/backups/{name}/restore")):
        assert res.status_code == 409 and res.json()["detail"].startswith(cedh.NO_TAKE_BACKS), res.text
    detail = client.post(f"/api/backups/{name}/restore").json()["detail"]
    assert detail == f"{cedh.NO_TAKE_BACKS} Go back to the lobby or close “Friday” before restoring a backup."
    client.app.state.services.hub.close(gid)
    assert client.post(f"/api/backups/{name}/restore").status_code == 200


def test_crash_recovery_keeps_a_cedh_table_locked(settings, card_db) -> None:
    first = TestClient(create_app(settings))  # no context manager: no lifespan, so no final autosave
    claim_host(first)
    gid, host, _ = cedh_table(first)
    act(first, gid, host)
    crash(first)

    with TestClient(create_app(settings)) as second:
        room = room_of(second, gid)
        assert room is not None and room.session.state.settings.cedh is True
        assert room.game.clock is not None and room.game.clock.settings.on is True
        refused(second.post(f"/api/games/{gid}/undo", json={}, headers=h(host)))
        saves = second.app.state.services.saves.list_all()
        assert any(s["game_id"] == gid and s["autosave"] for s in saves)


def test_a_casual_table_still_restores_and_saves(client) -> None:
    gid, host, _ = casual_table(client)
    room = room_of(client, gid)
    taken = client.post(f"/api/games/{gid}/snapshots", json={"name": "Before"}, headers=h(host))
    assert taken.status_code == 201, taken.text
    act(client, gid, host)
    assert client.post(f"/api/games/{gid}/snapshots/{taken.json()['id']}/restore", headers=h(host)).status_code == 200
    assert client.post(f"/api/games/{gid}/history/1/restore", headers=h(host)).status_code == 200
    saved = client.post(f"/api/games/{gid}/save", json={"name": "Mine"}, headers=h(host))
    assert saved.status_code == 201, saved.text
    assert client.post(f"/api/saves/{saved.json()['id']}/load", json={"mode": "local"}).status_code == 201
    assert room_of(client, gid) is not room  # (loaded over the casual table)
    made = client.post("/api/backups")
    assert made.status_code == 201, made.text
    assert client.post(f"/api/backups/{made.json()['name']}/restore").status_code == 200


def test_a_restored_backup_never_brings_a_cedh_table_back(settings, card_db) -> None:
    """A backup taken during a match holds its live-table journal: once the backup is restored, the match is not rebuilt from it
    (a casual table in the same backup is)."""
    with TestClient(create_app(settings)) as first:
        claim_host(first)
        gid, host, _ = cedh_table(first)
        act(first, gid, host)
        casual, alice, _ = casual_table(first)
        act(first, casual, alice)
        made = first.post("/api/backups")
        assert made.status_code == 201, made.text
        first.app.state.services.hub.close(gid)
        assert first.post(f"/api/backups/{made.json()['name']}/restore").status_code == 200

    with TestClient(create_app(settings)) as second:  # the restore is applied at this start
        hub = second.app.state.services.hub
        assert hub.get(gid) is None
        assert hub.get(casual) is not None
        assert not any(room.cedh_running for room in hub.rooms.values())


def _restore_a_backup_with(settings, spoil) -> tuple[str, str, str]:
    """A cEDH match and two casual tables live in a backup; ``spoil(services, gid, bad, good)`` damages it before it is taken. The
    cEDH table is closed and the backup restored (applied at the next start). Returns ``(cedh, bad casual, good casual)``."""
    with TestClient(create_app(settings)) as first:
        claim_host(first)
        gid, host, _ = cedh_table(first)
        act(first, gid, host)
        bad, alice, _ = casual_table(first)
        act(first, bad, alice)
        good, carol, _ = casual_table(first)
        act(first, good, carol)
        svc = first.app.state.services
        svc.autosave(svc.hub.get(bad))
        svc.autosave(svc.hub.get(good))
        time.sleep(0.05)
        act(first, gid, host)
        svc.autosave(svc.hub.get(gid))  # the cEDH table last in updated_at order (after the damaged one)
        spoil(svc, gid, bad, good)
        made = first.post("/api/backups")
        assert made.status_code == 201, made.text
        svc.hub.close(gid)
        assert first.post(f"/api/backups/{made.json()['name']}/restore").status_code == 200
    return gid, bad, good


def _rewrite_checkpoint(svc, game_id: str, change) -> None:
    ck = next(live.checkpoint for live in svc.journal.live() if live.game_id == game_id)
    with svc.app_db_lock:
        blob = svc.app_db.execute("SELECT payload FROM saves WHERE id = ?", (ck,)).fetchone()["payload"]
        svc.app_db.execute("UPDATE saves SET payload = ? WHERE id = ?", (change(blob), ck))
        svc.app_db.commit()


def _bad_history(svc, gid, bad, good) -> None:
    def change(blob: bytes) -> bytes:
        payload = decode(blob)
        payload["history"] = [1]  # an undo history that no longer replays: a TypeError, not a SaveFormatError
        return encode(payload)

    _rewrite_checkpoint(svc, bad, change)


def _no_cedh_table(client, gid: str) -> None:
    services = client.app.state.services
    assert services.hub.get(gid) is None
    assert not any(room.cedh_running for room in services.hub.rooms.values())
    assert all(live.game_id != gid for live in services.journal.live())  # its journal rows are gone from app.sqlite


def test_an_unreadable_table_in_a_restored_backup_never_brings_a_cedh_table_back(settings, card_db) -> None:
    """(security review M1) one checkpoint that no longer replays: start-up goes on, the cEDH match is not rebuilt, now or later."""
    gid, bad, good = _restore_a_backup_with(settings, _bad_history)
    with TestClient(create_app(settings)) as second:  # the restore is applied at this start
        _no_cedh_table(second, gid)
        assert second.app.state.services.hub.get(good) is not None  # casual tables still come back
        assert second.app.state.services.hub.get(bad) is None  # (recover_rooms forgets the one it can't read)
    with TestClient(create_app(settings)) as third:  # a plain start: still no cEDH table
        _no_cedh_table(third, gid)
        assert third.app.state.services.hub.get(good) is not None


def test_a_start_that_fails_after_the_restore_still_never_brings_a_cedh_table_back(settings, card_db, monkeypatch) -> None:
    """The guard is durable: the cEDH match's rows leave the staged database before it is swapped in, so a start that dies after
    the swap (here in the pre-migration backup) is followed by a plain start that has nothing to rebuild it from."""
    gid, _, good = _restore_a_backup_with(settings, lambda *_: None)

    def boom(*_args, **_kw):
        raise RuntimeError("power cut")

    with monkeypatch.context() as m:
        m.setattr("app.services.pre_migration_backup", boom)
        with pytest.raises(RuntimeError), TestClient(create_app(settings)):
            pass
    with TestClient(create_app(settings)) as third:
        _no_cedh_table(third, gid)
        assert third.app.state.services.hub.get(good) is not None


def test_an_unreadable_cedh_checkpoint_in_a_restored_backup_is_not_rebuilt(settings, card_db) -> None:
    def garbage(svc, gid, bad, good) -> None:
        _rewrite_checkpoint(svc, gid, lambda _blob: b"not a save")

    gid, _, good = _restore_a_backup_with(settings, garbage)
    with TestClient(create_app(settings)) as second:
        _no_cedh_table(second, gid)
        assert second.app.state.services.hub.get(good) is not None


def test_a_loose_cedh_flag_in_a_restored_backup_is_still_a_cedh_table(settings, card_db) -> None:
    """(security re-review) the guard reads the flag as the game does: a checkpoint saying ``"cedh": 1`` loads as a cEDH match, so it
    is not rebuilt either."""
    def loose(svc, gid, bad, good) -> None:
        def change(blob: bytes) -> bytes:
            payload = decode(blob)
            payload["state"]["settings"]["cedh"] = 1
            return encode(payload)

        _rewrite_checkpoint(svc, gid, change)

    gid, bad, good = _restore_a_backup_with(settings, loose)
    with TestClient(create_app(settings)) as second:
        _no_cedh_table(second, gid)
        assert second.app.state.services.hub.get(good) is not None
        assert second.app.state.services.hub.get(bad) is not None
