"""Playtest of an Omnath, Locus of Creation landfall deck ("elem"): big counter counts, REPEAT over a token the loop made, auto-pass with
Amulet of Vigor and a bounce land. Real Oracle text; replay and a save/load round trip (wave9c_kit.check) after each."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cards.importer import build_database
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

