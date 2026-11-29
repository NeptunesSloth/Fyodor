"""A trigger order question is always answerable (603.3b), however many triggers wait.

An answer names at most 250 options (``Choose.option_ids``). Second Harvest under Parallel Lives with constellation creatures out made 316
triggers at once, and the order question listed every one of them (316 picks required): no answer could ever be accepted and the game was
stuck. Identical triggers (one printed ability of same-named sources) have no order worth choosing among themselves (603.3b lets the
controller pick any order; the engine already keeps them together, AUTO ORDER IDENTICAL TRIGGERS): when the triggers don't fit in one
answer they are ordered as blocks, in the order they triggered within a block; blocks past what fits are one last block.
Every scenario checks the replay and a save/load round trip, and that the turn clock and the test opponent can answer.
"""

from __future__ import annotations

import time

import pytest

from app.cards.importer import build_database
from app.game import bot, clock_defaults, dummy
from app.game.actions import MAX_OPTION_IDS
from app.game.factory import PlayerSetup, new_game
from app.game.history import History
from app.game.session import GameSession
from app.rules import triggers
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act, deck, enable
from tests.test_rules_effects import replay_matches
from tests.test_rules_wave9b_exile_permission import build, reloaded

EXTRA = [
    card('Essence Warden', set_code='tst', number='Z90', mana_cost='{G}', cmc=1.0, type_line='Creature — Elf Shaman', oracle_text='Whenever another creature enters, you gain 1 life.', power='1', toughness='1', colors=['G'], color_identity=['G'], keywords=[]),  # noqa: E501
    card('Living Death', set_code='tst', number='Z91', mana_cost='{3}{B}{B}', cmc=5.0, type_line='Sorcery', oracle_text='Each player exiles all creature cards from their graveyard, then sacrifices all creatures they control, then puts all cards they exiled this way onto the battlefield.', colors=['B'], color_identity=['B'], keywords=[]),  # noqa: E501
]
BEARS = 130  # two watchers that each see 131 creatures enter: 262 triggers at once


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), *EXTRA], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def flood(cards, *, identical_auto=True):
    """Alice's graveyard holds Soul Warden, Essence Warden and 130 Grizzly Bears; Living Death puts them all onto the battlefield at once:
    each Warden sees the 131 other creatures enter (603.6a), 262 triggers to order. Returns the table with Living Death on the stack."""
    alice = deck(cards, "Krenko, Mob Boss", [(1, "Soul Warden"), (1, "Essence Warden"), (1, "Living Death"), (BEARS, "Grizzly Bears")])
    bob = deck(cards, "Atraxa, Praetors' Voice", [(10, "Island")])
    s = GameSession(enable(new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Bob", cards=bob)], shuffle=False)), cards=cards)
    act(s, "p1", type="pass_priority")  # → Alice's main phase
    if not identical_auto:
        act(s, "p1", type="set_prefs", auto_order_identical_triggers=False)
    mine = [c.id for c in s.state.cards.values() if c.owner == "p1" and c.name in ("Soul Warden", "Essence Warden", "Grizzly Bears")]
    act(s, "p1", type="move", card_ids=mine, to={"player": "p1", "zone": "graveyard"})
    death = next(c.id for c in s.state.cards.values() if c.name == "Living Death")
    act(s, "p1", type="move", card_ids=[death], to={"player": "p1", "zone": "hand"})
    act(s, "p1", type="add_mana", player="p1", mana={"B": 5})
    act(s, "p1", type="cast_spell", card_id=death)
    return s


def resolve_death(s):
    for _ in range(4):
        if s.state.rules.decision is not None:
            return
        act(s, s.state.rules.priority, type="pass_priority")


def order_decision(s):
    d = s.state.rules.decision
    assert d is not None and d.kind == "order", d
    return d


@pytest.mark.parametrize("identical_auto", [True, False])
def test_262_triggers_are_ordered_as_blocks_of_identical_ones(cards, identical_auto):
    s = flood(cards, identical_auto=identical_auto)
    life = s.state.players["p1"].life
    started = time.perf_counter()
    resolve_death(s)
    d = order_decision(s)
    asked = time.perf_counter() - started
    assert d.min_choices <= MAX_OPTION_IDS and d.max_choices <= MAX_OPTION_IDS and len(d.options) <= MAX_OPTION_IDS
    assert len(d.options) == 2  # Soul Warden's 131, Essence Warden's 131
    assert sorted(row["count"] for row in d.display["triggers"]) == [BEARS + 1, BEARS + 1]
    if not identical_auto:  # (AUTO ORDER IDENTICAL TRIGGERS off: 262 one by one can't be answered, so they are blocks all the same)
        return
    essence = next(o.id for o in d.options if o.label.startswith("Essence Warden"))
    soul = next(o.id for o in d.options if o.label.startswith("Soul Warden"))
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[essence, soul])  # Essence Warden's first on the stack: they resolve last
    assert s.state.rules.decision is None and s.state.zones["stack"]  # answered: on the stack (some may already have resolved)
    took = time.perf_counter() - started
    started = time.perf_counter()
    for _ in range(4 * BEARS):
        if not s.state.zones.get("stack"):
            break
        act(s, s.state.rules.priority, type="pass_priority", until="stack_empty")
    assert s.state.players["p1"].life == life + 2 * (BEARS + 1)  # every one of them resolved
    resolved = time.perf_counter() - started
    started = time.perf_counter()
    replay_matches(s)
    assert reloaded(s).state.model_dump(mode="json") == s.state.model_dump(mode="json")
    assert History.from_dict(s.history.to_dict()).rebuild().model_dump(mode="json") == s.state.model_dump(mode="json")
    print(f"\nLiving Death to the order question {asked:.2f}s, + the answer {took - asked:.2f}s, resolving the triggers {resolved:.2f}s, "
          f"replay + reloads {time.perf_counter() - started:.2f}s")


def test_the_turn_clock_and_the_test_opponent_answer_it(cards):
    s = flood(cards)
    resolve_death(s)
    d = order_decision(s)
    by_bot = [a for a in bot.decide(bot.observe(s.state, "p1", s.cards), s.cards) if a["type"] == "choose"]
    for answers in (clock_defaults.answers(s.state, "p1", s.cards), dummy.answers(d, state=s.state, info=s.cards), by_bot):
        assert answers and all(len(a["option_ids"]) <= MAX_OPTION_IDS for a in answers)
    act(s, "p1", **clock_defaults.answers(s.state, "p1", s.cards)[0])
    assert s.state.rules.decision is None and s.state.zones["stack"]
    replay_matches(s)


def test_blocks_past_the_limit_are_one_last_block():
    groups = [[f"t{i}"] for i in range(300)]
    blocks = triggers.order_blocks(groups, MAX_OPTION_IDS)
    assert len(blocks) == MAX_OPTION_IDS
    assert blocks[:-1] == groups[:MAX_OPTION_IDS - 1] and blocks[-1] == [f"t{i}" for i in range(MAX_OPTION_IDS - 1, 300)]
    assert triggers.order_blocks(groups[:5], MAX_OPTION_IDS) == groups[:5]


def test_no_decision_ever_needs_more_picks_than_an_answer_names(cards):
    """-- answerable decisions -- any other question that would need more than MAX_OPTION_IDS picks is refused as it would be asked (the
    action is refused and nothing changes: the table can do it by hand), never left open with no answer possible."""
    from app.game.errors import ActionError
    from app.game.rules_state import DecisionOption
    from app.rules.plan import Plan, decide

    s = build(cards)
    plan = Plan(s.state, "p1", s.cards, None)
    many = [DecisionOption(id=f"o{i}", label=f"Card {i}") for i in range(MAX_OPTION_IDS + 1)]
    with pytest.raises(ActionError, match="more than one answer can name") as refused:
        decide(plan, player="p2", kind="order", prompt="Order the cards: Secret Tutor", options=many, min_choices=len(many),
               max_choices=len(many), resume={"step": "order_library"})
    # the refusal reaches whoever acted, who may not be the decision's player: no prompt text (a generic message and the count only)
    assert "Secret" not in str(refused.value) and "Order the cards" not in str(refused.value)
    assert str(MAX_OPTION_IDS + 1) in str(refused.value)
    decide(plan, player="p1", kind="choose_cards", prompt="Choose up to 250", options=many, min_choices=0, max_choices=MAX_OPTION_IDS,
           resume={"step": "order_library"})  # (an "up to" choice among more is answerable)
