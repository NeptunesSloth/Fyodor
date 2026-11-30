"""Playtest of a Rakdos (Kuja) deck's loops: REPEAT, Yawgmoth's Will, escape targets, and hints, on real Oracle text.

Each test plays the loop by hand first, then checks REPEAT does exactly what playing it by hand does; replay and a save/load round trip
(wave9c_kit.check) after each.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cards.importer import build_database
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, card_named, check, mana

BIRGI = "Birgi, God of Storytelling // Harnfel, Horn of Bounty"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture()
def card_db(settings):
    base = {c["name"]: c for c in fixture_cards()}
    birgi = next(c for c in json.loads((FIXTURES / "brainstealer_dragon_cards.json").read_text(encoding="utf-8")) if c["name"] == BIRGI)
    extra = [birgi, *json.loads((FIXTURES / "rakdos_loops_cards.json").read_text(encoding="utf-8"))]
    for i, c in enumerate(extra):
        base[c["name"]] = card(c["name"], set_code="rkl", number=str(i), **{k: v for k, v in c.items() if k != "name"})
    settings.ensure_dirs()
    build_database(base.values(), settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def pool(s, pid="p1"):
    p = s.state.players[pid]
    return sum(p.mana.values()) + len(p.mana_units)


def stack(s):
    return [s.state.cards[cid].name for cid in s.state.zones.get("stack", [])]


def put(s, *names):
    for name in names:
        c = card_named(s, name)
        act(s, "p1", type="move", card_ids=[c.id], to={"zone": "battlefield", "player": "p1"})


def to_hand(s, *names):
    for name in names:
        c = card_named(s, name)
        act(s, "p1", type="move", card_ids=[c.id], to={"zone": "hand", "player": "p1"})


def last_log(s):
    return json.dumps(s.view("p1")["log"][-1], ensure_ascii=False)


# -- finding 1: each repeated action behaves as it does played by hand (HOLD PRIORITY) ------------------------------------------------
def birgi_loop(cards):
    """Ruby Medallion, Birgi; Seething Song on the stack (held); Reiterate with buyback copying it, played by hand once:
    cast Reiterate, pass (Birgi's trigger and Reiterate resolve), pass (the copy resolves): +1 R a loop."""
    s = build(cards, ["Ruby Medallion", BIRGI, "Seething Song", "Reiterate"])
    put(s, "Ruby Medallion", BIRGI)
    to_hand(s, "Seething Song", "Reiterate")
    act(s, "p1", type="set_prefs", hold_priority=True)
    mana(s, R=7)
    song, reiterate = card_named(s, "Seething Song"), card_named(s, "Reiterate")
    act(s, "p1", type="cast_spell", card_id=song.id)
    for _ in range(5):
        if s.state.zones["stack"] == [song.id]:
            break
        act(s, "p1", type="pass_priority")
    assert s.state.zones["stack"] == [song.id]
    for _ in range(2):
        before = pool(s)
        act(s, "p1", type="cast_spell", card_id=reiterate.id, buyback=True, targets=[song.id])
        for _ in range(2):  # (HOLD PRIORITY: Birgi's trigger and Reiterate, then the copy, one pass each)
            act(s, "p1", type="pass_priority")
        assert pool(s) == before + 1 and s.state.cards[reiterate.id].zone == "p1:hand"
    return s, song


def test_repeat_with_hold_priority_plays_each_action_as_by_hand(cards):
    s, song = birgi_loop(cards)
    recent = s.state.rules.recent["p1"]
    assert [p["type"] for p in recent[-3:]] == ["cast_spell", "pass_priority", "pass_priority"]
    before = pool(s)
    act(s, "p1", type="repeat_sequence", count=3, times=5)
    assert "repeated the sequence ×5" in last_log(s) and "stopped" not in last_log(s)
    assert s.state.zones["stack"] == [song.id] and pool(s) == before + 5
    check(s)
