"""Playtest of a Vivi Ornitier deck: damage from a source that left (LKI), Vivi's mana ability (copied, its split, X = 0), Treasure
payments, and REPEAT over trigger-order prompts. Real Oracle text; replay and a save/load round trip (wave9c_kit.check) after each."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cards.importer import build_database
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, card_named, check, mana

VIVI = "Vivi Ornitier"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture()
def card_db(settings):
    base = {c["name"]: c for c in fixture_cards()}
    extra = [*json.loads((FIXTURES / "rakdos_loops_cards.json").read_text(encoding="utf-8")),
             *json.loads((FIXTURES / "vivi_loops_cards.json").read_text(encoding="utf-8"))]
    for i, c in enumerate(extra):
        base[c["name"]] = card(c["name"], set_code="vvl", number=str(i), **{k: v for k, v in c.items() if k != "name"})
    settings.ensure_dirs()
    build_database(base.values(), settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def put(s, *names, pid="p1"):
    for name in names:
        c = card_named(s, name, pid)
        act(s, pid, type="move", card_ids=[c.id], to={"zone": "battlefield", "player": pid})


def to_hand(s, *names):
    for name in names:
        c = card_named(s, name)
        act(s, "p1", type="move", card_ids=[c.id], to={"zone": "hand", "player": "p1"})


def pool(s, pid="p1"):
    p = s.state.players[pid]
    return sum(p.mana.values()) + len(p.mana_units)


def answer(s, pick, limit=40):
    """Pass and answer (``pick(d)`` the option ids) until the stack is empty."""
    for _ in range(limit):
        d = s.state.rules.decision
        if d is not None:
            act(s, d.player, type="choose", decision_id=d.id, option_ids=pick(d))
        elif s.state.zones.get("stack"):
            act(s, s.state.rules.priority, type="pass_priority")
        else:
            return
    raise AssertionError("never settled")


# -- finding 1: a damage source that left deals its damage as it last existed ------------------------------------------------------------
def test_vivis_ping_is_dealt_after_vivi_was_blinked(cards):
    """Opt cast with Vivi Ornitier and Displacer Kitten out: Vivi's trigger goes on the stack first, the Kitten's on top blinks Vivi (a new
    object, 400.7). Vivi's trigger still deals 1 damage to each opponent, Vivi as it last existed being the source (113.7a, 608.2h); only
    the +1/+1 counter has no object to go on."""
    s = build(cards, [VIVI, "Displacer Kitten", "Opt"])
    put(s, VIVI, "Displacer Kitten")
    to_hand(s, "Opt")
    vivi = card_named(s, VIVI)
    mana(s, U=1)
    life = s.state.players["p2"].life
    act(s, "p1", type="cast_spell", card_id=card_named(s, "Opt").id)

    def pick(d):
        if d.kind == "order":
            vivi_first = [o.id for o in d.options if "Vivi" in (o.label or "")] + [o.id for o in d.options if "Kitten" in (o.label or "")]
            return vivi_first
        if "Displacer Kitten" in (d.prompt or "") and any(o.id == vivi.id for o in d.options):
            return [vivi.id]
        return [d.options[0].id] if d.options and d.min_choices else []
    answer(s, pick)
    assert s.state.cards[vivi.id].zone == "p1:battlefield" and not s.state.cards[vivi.id].counters.get("+1/+1")
    assert s.state.players["p2"].life == life - 1
    check(s)
