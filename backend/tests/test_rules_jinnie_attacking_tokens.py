"""Jinnie Fay, Jetmir's Second ("If you would create one or more tokens, you may instead create that many 2/2 green Cat creature tokens with
haste or that many 3/1 green Dog creature tokens with vigilance") with a token maker whose tokens enter attacking (508.4): Brimaz, King of
Oreskos ("create a 1/1 white Cat Soldier creature token with vigilance that's attacking"), Hero of Bladehold ("create two 1/1 white Soldier
creature tokens that are tapped and attacking") and Stampede Surfer ("for each opponent, you create a 2/2 green Boar creature token that's
tapped and attacking that opponent"). Real Oracle text (tests/fixtures/jinnie_attacking_cards.json, from data/cards.sqlite).

614.1a, 616.1: Jinnie Fay's replacement is optional, so its controller is asked, exactly as for a plain token maker; the tokens made instead
are still created by the same instruction, so they enter "tapped and attacking" / "attacking" as the instruction says (508.4; the
replacement changes which tokens are made, not how the instruction puts them onto the battlefield). Every scenario checks replay and a
save/load round trip (``check``).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cards.images import ImageStore
from app.cards.importer import build_database
from app.cards.repository import CardRepository
from app.game.factory import PlayerSetup, new_game
from app.game.session import GameSession
from app.rules import coverage
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act, deck, enable
from tests.test_rules_conditionals import until
from tests.wave9c_kit import check, put

DATA = json.loads((Path(__file__).parent / "fixtures" / "jinnie_attacking_cards.json").read_text("utf-8"))
KNOWN = {c["name"] for c in fixture_cards()}
EXTRA = [card(c["name"], set_code="jat", number=f"J{i:02d}", **{k: v for k, v in c.items() if k != "name"})
         for i, c in enumerate(DATA) if c["name"] not in KNOWN]
JINNIE = "Jinnie Fay, Jetmir's Second"


@pytest.fixture()
def cards(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), *EXTRA], settings.cards_db_path, meta={"bulk_type": "test"})
    repo = CardRepository(settings.cards_db_path, ImageStore(settings.images_dir))
    yield repo
    repo.close()


@pytest.mark.parametrize("name", [JINNIE, "Brimaz, King of Oreskos", "Hero of Bladehold", "Stampede Surfer"])
def test_every_card_is_full(cards, name):
    assert coverage.of_card_data(cards.resolve(name)).level == "FULL"


def table(cards, maker, players=2):
    names = [JINNIE, maker]
    seats = [PlayerSetup("Alice", cards=deck(cards, "Krenko, Mob Boss", [*((1, n) for n in names), (9, "Forest")])),
             PlayerSetup("Bob", cards=deck(cards, "Atraxa, Praetors' Voice", [(10, "Island")])),
             PlayerSetup("Carol", cards=deck(cards, "Krenko, Mob Boss", [(10, "Mountain")]))][:players]
    s = GameSession(enable(new_game(seats, shuffle=False)), cards=cards)
    act(s, "p1", type="pass_priority")  # → Alice's main phase
    for pid in s.state.players:  # (a wall each, so that combat waits for the blockers to be declared)
        act(s, pid, type="create_token", player=pid, token={"name": f"Wall {pid}", "type_line": "Token Creature — Wall", "power": "0",
                                                             "toughness": "4", "text": "Defender"})
    put(s, JINNIE)
    attacker = put(s, maker)
    act(s, "p1", type="create_token", player="p1", token={"name": "Haste Granter", "type_line": "Token Enchantment", "text":
                                                          "Creatures you control have haste."})
    until(s, lambda s: s.state.rules.decision is not None and s.state.rules.decision.kind == "declare_attackers")
    act(s, "p1", type="declare_attackers", attackers=[{"card_id": attacker.id, "target": "p2"}])
    return s


def jinnie_question(s):
    """Let the attack trigger go on the stack and start resolving, up to Jinnie Fay's question."""
    for _ in range(20):
        d = s.state.rules.decision
        if d is not None and d.kind != "declare_blockers" and d.player == "p1" and any("Cat" in o.label for o in d.options):
            return d
        assert d is None or d.kind != "declare_blockers", "the tokens were made without Jinnie Fay's question"
        if d is not None:  # (the order of the attack triggers: Hero of Bladehold's battle cry)
            act(s, d.player, type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][: max(1, d.min_choices)])
        else:
            act(s, s.state.rules.priority, type="pass_priority")
    raise AssertionError("no Jinnie Fay question")


def answer(s, d, word):
    act(s, d.player, type="choose", decision_id=d.id, option_ids=[next(o.id for o in d.options if word in o.label)])


def to_blocks(s):
    for _ in range(30):
        d = s.state.rules.decision
        if d is not None and d.kind == "declare_blockers":
            return
        if d is not None:
            act(s, d.player, type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][: max(1, d.min_choices)])
        else:
            act(s, s.state.rules.priority, type="pass_priority")
    raise AssertionError("never got to blockers")


def tokens(s, name):
    return [c for c in s.state.cards.values() if c.is_token and c.name == name and c.zone == "p1:battlefield"]


@pytest.mark.parametrize("maker,n,tapped", [("Brimaz, King of Oreskos", 1, False), ("Hero of Bladehold", 2, True)])
@pytest.mark.parametrize("word,made", [("Cat", "Cat"), ("Dog", "Dog")])
def test_jinnie_fay_is_asked_and_the_tokens_made_instead_enter_attacking(cards, maker, n, tapped, word, made):
    s = table(cards, maker)
    d = jinnie_question(s)
    check(s)  # (a save and a load with the question pending)
    answer(s, d, word)
    to_blocks(s)
    got = tokens(s, made)
    assert len(got) == n and all(c.attacking is not None and c.attacking.id == "p2" for c in got)
    assert all(c.tapped is tapped for c in got)
    assert not tokens(s, "Cat Soldier") and not tokens(s, "Soldier")
    check(s)


def test_jinnie_fay_declined_the_printed_tokens_enter_attacking(cards):
    s = table(cards, "Brimaz, King of Oreskos")
    d = jinnie_question(s)
    answer(s, d, "Cat Soldier") if any("Cat Soldier" in o.label for o in d.options) else act(
        s, "p1", type="choose", decision_id=d.id, option_ids=[next(o.id for o in d.options if "Cat" not in o.label and "Dog" not in o.label)])
    to_blocks(s)
    (cat,) = tokens(s, "Cat Soldier")
    assert cat.attacking is not None and cat.attacking.id == "p2" and not tokens(s, "Cat")
    check(s)


def test_stampede_surfer_with_jinnie_fay_each_dog_attacks_its_opponent(cards):
    """Each opponent's creation is its own event (616.1), so Jinnie Fay is offered for each."""
    s = table(cards, "Stampede Surfer", players=3)
    for _ in range(2):
        answer(s, jinnie_question(s), "Dog")
    to_blocks(s)
    dogs = tokens(s, "Dog")
    assert sorted(c.attacking.id for c in dogs if c.attacking is not None) == ["p2", "p3"] and all(c.tapped for c in dogs)
    check(s)
