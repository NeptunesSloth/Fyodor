"""Ripple revealing several cards with the spell's name (702.60a), real Oracle text (CR 2026-09-25).

702.60a: "When you cast this spell, you may reveal the top N cards of your library. You may cast any of the revealed cards with the same name as
this spell without paying their mana costs. Put all revealed cards not cast this way on the bottom of your library in any order." With several
copies revealed (Thrumming Stone and a deck of Hare Apparent) each one may be cast, one after the other, as the ability resolves (608.2g); each is
its own "cast it?" question and its own spell (with ripple of its own: 702.60b, it triggers as it is cast); the rest go on the bottom in one order.
Every scenario checks the replay and a save/load round trip.
"""

from __future__ import annotations

import pytest

from app.cards.importer import build_database
from app.rules import coverage
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.test_rules_effects import replay_matches
from tests.wave9c_kit import build, mana, put, reloaded

EXTRA = [
    card('Thrumming Stone', set_code='tst', number='R01', mana_cost='{5}', cmc=5.0, type_line='Legendary Artifact', oracle_text='Spells you cast have ripple 4. (Whenever you cast a spell, you may reveal the top four cards of your library. You may cast spells with the same name as that spell from among the revealed cards without paying their mana costs. Put the rest on the bottom of your library.)', colors=[], color_identity=[], keywords=[]),  # noqa: E501
    card('Hare Apparent', set_code='tst', number='R02', mana_cost='{1}{W}', cmc=2.0, type_line='Creature — Rabbit Noble', oracle_text='When this creature enters, create a number of 1/1 white Rabbit creature tokens equal to the number of other creatures you control named Hare Apparent.\nA deck can have any number of cards named Hare Apparent.', power='2', toughness='2', colors=['W'], color_identity=['W'], keywords=[]),  # noqa: E501
]


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), *EXTRA], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


@pytest.mark.parametrize("name", [c["name"] for c in EXTRA])
def test_coverage_full(cards, name):
    assert coverage.of_card_data(cards.resolve(name)).level == "FULL"


def check(s):
    replay_matches(s)
    replay_matches(reloaded(s))
    assert reloaded(s).state.model_dump(mode="json") == s.state.model_dump(mode="json")


def hares_on_top(cards, copies=3):
    """Thrumming Stone out; one Hare Apparent in p1's hand, the others on top of the library (then Forests)."""
    s = build(cards, ["Thrumming Stone", *["Hare Apparent"] * copies])
    put(s, "Thrumming Stone")
    hares = [c.id for c in s.state.cards.values() if c.name == "Hare Apparent" and c.owner == "p1"]
    act(s, "p1", type="move", card_ids=[hares[0]], to={"zone": "hand"})
    for h in hares[1:]:
        act(s, "p1", type="move", card_ids=[h], to={"player": "p1", "zone": "library"}, position="top")
    mana(s, W=1, C=1)
    return s, hares


def run(s, cast=lambda card_id: True, limit=80):
    """Play it out: reveal (yes), each "cast it?" as ``cast`` says (recording the card asked about), each order as offered."""
    asked: list[str] = []
    for _ in range(limit):
        d = s.state.rules.decision
        if d is None:
            if not s.state.zones.get("stack"):
                return asked
            act(s, s.state.rules.priority, type="pass_priority")
            continue
        if (d.resume or {}).get("step") == "suspend_cast":
            cid = d.resume["card"]
            asked.append(cid)
            act(s, d.player, type="choose", decision_id=d.id, option_ids=["yes" if cast(cid) else "no"])
        else:
            act(s, d.player, type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][: max(1, d.min_choices)])
    raise AssertionError("never settled")


def test_ripple_casts_each_revealed_copy(cards):
    s, hares = hares_on_top(cards)
    act(s, "p1", type="cast_spell", card_id=hares[0])
    asked = run(s)
    assert set(asked) == set(hares[1:])  # each revealed Hare Apparent was offered, one after the other
    assert all(s.state.cards[h].zone == "p1:battlefield" for h in hares)  # all three cast (the two free) and resolved
    assert not any("cast them by hand" in " ".join(p.t or "" for p in e.parts) for e in s.state.log)
    library = s.state.zones["p1:library"]
    assert len(library) == 9 and not set(hares) & set(library)  # the Forests revealed went to the bottom
    assert not s.state.rules.free_casts and s.state.rules.free_cast_then is None
    check(s)


def test_ripple_with_some_copies_declined_puts_them_on_the_bottom(cards):
    s, hares = hares_on_top(cards)
    first_four = s.state.zones["p1:library"][:4]  # (ripple 4: the two Hares on top, then two Forests)
    later = s.state.zones["p1:library"][4:12]  # (what the two cast copies' own ripples can reveal next, 702.60b)
    act(s, "p1", type="cast_spell", card_id=hares[0])
    declined = hares[1]
    asked = run(s, cast=lambda cid: cid != declined)
    assert set(asked) >= set(hares[1:])
    assert s.state.cards[declined].zone == "p1:library"
    # put on the bottom with the rest of the first reveal (702.60a): those three are one block, and only cards the later ripples revealed
    # (put on the bottom after them) are below it
    library = s.state.zones["p1:library"]
    rest = [c for c in first_four if c != hares[2]]
    at = sorted(library.index(c) for c in rest)
    assert declined in rest and at == list(range(at[0], at[0] + len(rest)))
    assert set(library[at[-1] + 1:]) <= set(later) and not set(library[:at[0]]) & set(first_four)
    assert s.state.cards[hares[2]].zone == "p1:battlefield" and s.state.cards[hares[0]].zone == "p1:battlefield"
    assert not s.state.rules.free_casts and s.state.rules.free_cast_then is None
    check(s)


def test_a_save_between_the_two_questions(cards):
    s, hares = hares_on_top(cards)
    act(s, "p1", type="cast_spell", card_id=hares[0])
    for _ in range(40):
        d = s.state.rules.decision
        if d is not None and (d.resume or {}).get("step") == "suspend_cast":
            break
        if d is None:
            act(s, s.state.rules.priority, type="pass_priority")
        else:
            act(s, d.player, type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][: max(1, d.min_choices)])
    act(s, "p1", type="choose", decision_id=d.id, option_ids=["yes"])
    s = reloaded(s)  # a save and a load while the second copy's question is open
    d = s.state.rules.decision
    assert d is not None and (d.resume or {}).get("step") == "suspend_cast" and d.resume["card"] in hares[1:]
    run(s)
    assert all(s.state.cards[h].zone == "p1:battlefield" for h in hares)
    check(s)
