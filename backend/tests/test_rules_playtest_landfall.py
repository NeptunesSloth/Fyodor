"""Playtest of an Omnath, Locus of Creation landfall deck ("elem"): big counter counts, REPEAT over a token the loop made, auto-pass with
Amulet of Vigor and a bounce land. Real Oracle text; replay and a save/load round trip (wave9c_kit.check) after each."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cards.importer import build_database
from app.rules import casting
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, card_named, check

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture()
def card_db(settings):
    base = {c["name"]: c for c in fixture_cards()}
    for i, c in enumerate(json.loads((FIXTURES / "landfall_cards.json").read_text(encoding="utf-8"))):
        base[c["name"]] = card(c["name"], set_code="lfl", number=str(i), **{k: v for k, v in c.items() if k != "name"})
    settings.ensure_dirs()
    build_database(base.values(), settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def put(s, *names, pid="p1"):
    for name in names:
        c = card_named(s, name, pid)
        act(s, pid, type="move", card_ids=[c.id], to={"zone": "battlefield", "player": pid})


def settle(s, pick=lambda d: [d.options[0].id], limit=60):
    for _ in range(limit):
        d = s.state.rules.decision
        if d is not None:
            act(s, d.player, type="choose", decision_id=d.id, option_ids=pick(d))
        elif s.state.zones.get("stack"):
            act(s, s.state.rules.priority, type="pass_priority")
        else:
            return
    raise AssertionError("never settled")


# -- finding 1: doubling a very large counter count is one instruction, not hundreds of steps -------------------------------------------
def test_mossborn_hydra_doubles_hundreds_of_thousands_of_counters(cards):
    """Mossborn Hydra with 100,000 +1/+1 counters and three land plays (Azusa, Lost but Seeking): each landfall trigger doubles them
    (701.10e: it gets that many more) and simply resolves (608.2). The counters of one instruction go on in one step (122.6), so the
    size of the number never reaches the engine's step valve: the third land was refused, and the table was stuck with it."""
    s = build(cards, ["Mossborn Hydra", "Azusa, Lost but Seeking"])
    put(s, "Mossborn Hydra", "Azusa, Lost but Seeking")
    hydra = card_named(s, "Mossborn Hydra")
    act(s, "p1", type="set_counter", card_id=hydra.id, kind="+1/+1", value=100000)
    forests = [c for c in s.state.cards.values() if c.name == "Forest" and c.owner == "p1" and c.zone == "p1:library"][:3]
    act(s, "p1", type="move", card_ids=[c.id for c in forests], to={"zone": "hand", "player": "p1"})
    for n, forest in enumerate(forests, 1):
        act(s, "p1", type="play_land", card_id=forest.id)
        settle(s)
        assert s.state.cards[hydra.id].counters["+1/+1"] == 100000 * 2 ** n
    check(s)


def test_a_client_still_cannot_add_more_than_a_thousand_counters_at_once(cards):
    s = build(cards, ["Mossborn Hydra"])
    put(s, "Mossborn Hydra")
    with pytest.raises(Exception, match="1000"):
        act(s, "p1", type="counter", card_ids=[card_named(s, "Mossborn Hydra").id], kind="+1/+1", delta=1001)


# -- finding 2: REPEAT follows a token the loop itself made, sacrificed the next time round ----------------------------------------------
def _label(s, d, word):
    return [next(o.id for o in d.options if word in o.label)]


def _forays(s, d):
    """Sacrifice the Elemental, fetch a Forest, aim Omnath's damage at Bob, take {G} from Lotus Cobra, any trigger order."""
    if d.min_choices > 1:  # (the order of the landfall triggers: as offered)
        return [o.id for o in d.options][:d.min_choices]
    for word in ("Elemental", "Forest", "Bob", "{G}"):
        if any(word in o.label for o in d.options):
            return _label(s, d, word)
    return [d.options[0].id]


def test_repeat_sacrifices_the_token_the_last_iteration_made(cards):
    """Perilous Forays + Omnath, Locus of Rage + Lotus Cobra: "{1}, Sacrifice a creature: search for a land …" sacrifices the Elemental the
    landfall trigger of the iteration before made (a new object each time, 400.7), and the land it fetches makes the next one. REPEAT
    stands in the token the previous iteration made for the one the recorded run sacrificed, as it does in a loop of answers."""
    s = build(cards, ["Perilous Forays", "Omnath, Locus of Rage", "Lotus Cobra"], forests=14)
    put(s, "Perilous Forays", "Omnath, Locus of Rage", "Lotus Cobra")
    forest = next(c for c in s.state.cards.values() if c.name == "Forest" and c.owner == "p1" and c.zone == "p1:library")
    act(s, "p1", type="move", card_ids=[forest.id], to={"zone": "hand", "player": "p1"})
    act(s, "p1", type="play_land", card_id=forest.id)
    settle(s, lambda d: _forays(s, d))
    forays = card_named(s, "Perilous Forays")

    def lands():
        return sum(1 for c in s.state.cards.values() if c.name == "Forest" and c.zone == "p1:battlefield")

    for _ in range(2):
        start = len(s.state.rules.recent["p1"])
        act(s, "p1", type="activate_ability", card_id=forays.id, ability=0)
        settle(s, lambda d: _forays(s, d))
    count = len(s.state.rules.recent["p1"]) - start
    had, life = lands(), s.state.players["p2"].life
    act(s, "p1", type="repeat_sequence", count=count, times=3)
    assert lands() == had + 3
    assert s.state.players["p2"].life == life - 9  # (Omnath, Locus of Rage: 3 damage for each Elemental that died)
    assert sum(1 for c in s.state.cards.values() if c.name == "Elemental" and c.zone == "p1:battlefield") == 1
    check(s)


def test_a_shuffle_is_only_repeated_when_nothing_reads_the_library_order():
    """732.2a: an iteration that shuffles is repeated only if what it does can't depend on the shuffle: a card that left a library was
    named by the player's own answer, and nothing drew, milled or looked at the top."""
    from types import SimpleNamespace

    from app.rules.engine import _deterministic

    table = SimpleNamespace(cards={"a": SimpleNamespace(zone="p1:library"), "b": SimpleNamespace(zone="p1:library")})
    search = [{"type": "move", "card_ids": ["a"]}, {"type": "shuffle"}]
    assert _deterministic(search, table, {"a"})
    assert not _deterministic(search, table, set())  # (a card nobody named left the library)
    assert not _deterministic([*search, {"type": "draw"}], table, {"a"})
    assert not _deterministic([{"type": "coin"}], table, set())
    assert _deterministic([{"type": "move", "card_ids": ["b"]}], table, set())  # (no shuffle: as it always was)


# -- finding 3: no automatic pass over the last chance to tap a mana source that is about to leave ---------------------------------------
def _sanctuary_played(cards):
    s = build(cards, ["Amulet of Vigor", "Selesnya Sanctuary"])
    put(s, "Amulet of Vigor", "Forest")
    land = card_named(s, "Selesnya Sanctuary")
    act(s, "p1", type="move", card_ids=[land.id], to={"zone": "hand", "player": "p1"})
    act(s, "p1", type="play_land", card_id=land.id)
    d = s.state.rules.decision  # (the order of Amulet's untap and the Sanctuary's own trigger: the untap resolves first)
    if d is not None:
        act(s, "p1", type="choose", decision_id=d.id, option_ids=sorted((o.id for o in d.options), key=lambda i: "Amulet" in next(
            o.label for o in d.options if o.id == i)))
    return s, land


def test_priority_with_the_untapped_bounce_land_before_its_own_trigger_returns_it(cards):
    """Amulet of Vigor + Selesnya Sanctuary, default settings: Amulet's trigger untaps the Sanctuary, and its own "return a land you
    control to its owner's hand" is next. The player gets priority after the untap resolves (117.3b) instead of an automatic pass, so
    the Sanctuary can be tapped for mana (605.3a) before it is returned: their own ability on top of the stack is about to take an
    untapped mana source of theirs."""
    s, land = _sanctuary_played(cards)
    r = s.state.rules
    assert r.decision is None and r.priority == "p1" and len(s.state.zones["stack"]) == 1
    assert not s.state.cards[land.id].tapped
    act(s, "p1", type="activate_ability", card_id=land.id, ability=casting.mana_abilities(s.state, s.state.cards[land.id], s.cards)[0][0])
    act(s, "p1", type="pass_priority")
    d = s.state.rules.decision
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[next(o.id for o in d.options if "Sanctuary" in o.label)])
    assert s.state.cards[land.id].zone == "p1:hand"
    assert sum(s.state.players["p1"].mana.values()) + len(s.state.players["p1"].mana_units) == 2  # ({G}{W}, floating)
    check(s)


def test_a_tapped_bounce_land_is_still_passed_over(cards):
    """Without Amulet of Vigor the Sanctuary enters tapped and nothing untapped can be returned with mana still in it: no extra stop."""
    s = build(cards, ["Selesnya Sanctuary"])
    put(s, "Forest")
    act(s, "p1", type="tap", card_ids=[card_named(s, "Forest").id])
    land = card_named(s, "Selesnya Sanctuary")
    act(s, "p1", type="move", card_ids=[land.id], to={"zone": "hand", "player": "p1"})
    act(s, "p1", type="play_land", card_id=land.id)
    assert s.state.rules.decision is not None and "Return" in s.state.rules.decision.prompt
