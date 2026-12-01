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


# -- finding 5: a copied "X is this permanent's power" reads the permanent that now has it -------------------------------------------------
def mana_ability_index(s, cid):
    from app.rules.plan import Plan

    ch = Plan(s.state, "p1", s.cards, None).ch(s.state.cards[cid])
    return next(a.index for a in ch.abilities if "Add X mana" in a.text), ch.pt[0] if ch.pt else 0


def test_marvin_and_quicksilver_elemental_use_vivis_mana_ability_with_their_own_power(cards):
    """Marvin, Murderous Mimic has Vivi Ornitier's activated abilities; Quicksilver Elemental gains them. The copied ability reads "where X
    is this permanent's power" (the name becomes the copier's, 707.9 / 113.2): X is the power of the permanent that activates it."""
    s = build(cards, [VIVI, "Marvin, Murderous Mimic", "Quicksilver Elemental"])
    put(s, VIVI, "Marvin, Murderous Mimic", "Quicksilver Elemental")
    marvin, qe, vivi = card_named(s, "Marvin, Murderous Mimic"), card_named(s, "Quicksilver Elemental"), card_named(s, VIVI)
    index, power = mana_ability_index(s, marvin.id)
    before = pool(s)
    act(s, "p1", type="activate_ability", card_id=marvin.id, ability=index)
    answer(s, lambda d: [d.options[0].id])
    assert pool(s) == before + power and power > 0
    mana(s, U=1)
    act(s, "p1", type="activate_ability", card_id=qe.id, ability=0, targets=[vivi.id])
    answer(s, lambda d: [d.options[0].id])
    index, power = mana_ability_index(s, qe.id)
    before = pool(s)
    act(s, "p1", type="activate_ability", card_id=qe.id, ability=index)
    answer(s, lambda d: [d.options[0].id])
    assert pool(s) == before + power and power > 0
    check(s)


# -- finding 6: Vivi's mana as a readable split; X = 0 ---------------------------------------------------------------------------------
def vivi_with_power(s, n):
    vivi = card_named(s, VIVI)
    put(s, VIVI)
    if n:
        act(s, "p1", type="counter", card_ids=[vivi.id], kind="+1/+1", delta=n)
    return vivi


def test_vivis_mana_split_is_asked_as_a_number_of_blue(cards):
    """X = 12: thirteen ways to split the mana (106.1, any combination of {U} and/or {R}). Each option says how many of each ("9 {U} + 3
    {R}"), not twelve symbols, and the question carries the split (display "mana_split": the option for each number of {U}) so the table
    can ask for one number; any answerer that picks an option still answers it."""
    s = build(cards, [VIVI])
    vivi = vivi_with_power(s, 12)
    act(s, "p1", type="activate_ability", card_id=vivi.id, ability=0)
    d = s.state.rules.decision
    assert d is not None and len(d.options) == 13
    assert all(len(o.label) < 24 for o in d.options) and any(o.label == "9 {U} + 3 {R}" for o in d.options)
    split = d.display or {}
    assert split.get("kind") == "mana_split" and split.get("colors") == ["U", "R"] and split.get("total") == 12
    nine_blue = split["ids"][9]
    assert next(o.label for o in d.options if o.id == nine_blue) == "9 {U} + 3 {R}"
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[nine_blue])
    assert s.state.players["p1"].mana.get("U", 0) + sum(1 for u in s.state.players["p1"].mana_units if u.sym == "U") == 9
    assert pool(s) == 12
    check(s)


def test_vivi_with_power_0_can_activate_its_mana_ability(cards):
    """X = 0 is a legal value (107.3, 605.3a: nothing stops the ability; it adds no mana) and the activation counts for "only once each
    turn" (602.5b)."""
    from app.game.errors import ActionError

    s = build(cards, [VIVI])
    vivi = vivi_with_power(s, 0)
    act(s, "p1", type="activate_ability", card_id=vivi.id, ability=0)
    assert s.state.rules.decision is None and pool(s) == 0
    act(s, "p1", type="counter", card_ids=[vivi.id], kind="+1/+1", delta=2)
    with pytest.raises(ActionError):
        act(s, "p1", type="activate_ability", card_id=vivi.id, ability=0)
    check(s)
