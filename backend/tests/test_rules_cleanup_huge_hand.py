"""Cleanup with a hand far over the maximum hand size (514.1): the discard question stays answerable.

514.1: "if the active player's hand contains more cards than their maximum hand size (normally seven), they discard enough cards to
reduce their hand size to that number." An answer names at most 250 options (``Choose.option_ids``): with 260 cards in hand and a
maximum of seven, "discard 253" could never be answered in one answer, so the turn could never end. Past what one answer names, the
discard question is asked a page at a time (app/rules/answer_pages.py ``pick``: 250, then the rest, among the cards not chosen yet), and
the cards are discarded together once every one is chosen, as one answer would have discarded them. That works for any hand and any
maximum (a hand of 520 with a maximum of 260 discards 260: two pages). Every scenario checks the replay and a save/load round trip, and
that the turn clock and the test opponent can answer.
"""

from __future__ import annotations

import pytest

from app.cards.importer import build_database
from app.game import bot, clock_defaults, dummy
from app.game.actions import MAX_OPTION_IDS
from app.game.factory import PlayerSetup, new_game
from app.game.history import History
from app.game.session import GameSession
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act, deck, enable
from tests.test_rules_effects import replay_matches
from tests.test_rules_wave9b_exile_permission import reloaded

HAND = 260
# (a test card: "Your maximum hand size is N." is a real wording, Twenty-Toed Toad's and The Ten Rings'; 260 is past one answer)
WIDE = card("Wide Desk", set_code="tst", number="HH1", mana_cost="{1}", cmc=1.0, type_line="Artifact",
            oracle_text="Your maximum hand size is 260.", colors=[], color_identity=[], keywords=[])


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), WIDE], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def huge_hand(cards, hand=HAND, *, seats=2, desk=False):
    """Alice (no way out of the cleanup discard) holds ``hand`` cards and passes her turn: the cleanup question waits. ``desk``: Wide Desk
    is on her battlefield (maximum hand size 260)."""
    alice = deck(cards, "Krenko, Mob Boss", [(hand + 20, "Forest"), *([(1, "Wide Desk")] if desk else [])])
    others = [PlayerSetup(name, cards=deck(cards, "Atraxa, Praetors' Voice", [(10, "Island")])) for name in ("Bob", "Carol")[: seats - 1]]
    s = GameSession(enable(new_game([PlayerSetup("Alice", cards=alice), *others], shuffle=False)), cards=cards)
    act(s, "p1", type="pass_priority")  # → Alice's main phase
    if desk:
        wide = next(c.id for c in s.state.cards.values() if c.name == "Wide Desk")
        act(s, "p1", type="move", card_ids=[wide], to={"player": "p1", "zone": "battlefield"})
    while len(s.state.zones["p1:hand"]) < hand:
        more = [c for c in s.state.zones["p1:library"] if s.state.cards[c].name == "Forest"]
        more = more[: min(MAX_OPTION_IDS, hand - len(s.state.zones["p1:hand"]))]
        act(s, "p1", type="move", card_ids=more, to={"zone": "hand"})
    assert len(s.state.zones["p1:hand"]) == hand
    for _ in range(40):
        d = s.state.rules.decision
        if d is not None and d.kind == "choose_cards" and d.player == "p1" and s.state.turn.phase == "cleanup":
            return s
        if d is not None and d.kind == "declare_attackers":
            act(s, d.player, type="declare_attackers", attackers=[])
        else:
            assert d is None, d
            act(s, s.state.rules.priority, type="pass_priority")
    raise AssertionError("no cleanup question")


def check(s):
    replay_matches(s)
    assert reloaded(s).state.model_dump(mode="json") == s.state.model_dump(mode="json")
    assert History.from_dict(s.history.to_dict()).rebuild().model_dump(mode="json") == s.state.model_dump(mode="json")


def test_a_player_discards_253_of_260_in_two_pages(cards):
    s = huge_hand(cards)
    hand = list(s.state.zones["p1:hand"])
    d = s.state.rules.decision
    assert d.player == "p1" and d.kind == "choose_cards" and len(d.options) == HAND
    assert d.min_choices == d.max_choices == MAX_OPTION_IDS
    assert d.prompt == "Discard 253 cards down to your maximum hand size (7): choose 250 now, the rest next"
    check(s)  # (a save with the question open)
    s = reloaded(s)
    first = hand[5:5 + MAX_OPTION_IDS]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=first)
    d = s.state.rules.decision
    assert d.min_choices == d.max_choices == 3 and {o.id for o in d.options} == set(hand) - set(first)
    assert "(250 of 253 so far)" in d.prompt
    assert sorted(s.state.zones["p1:hand"]) == sorted(hand)  # (nothing is discarded until every card is chosen)
    check(s)  # (a save between the pages)
    s = reloaded(s)
    second = hand[:3]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=second)
    assert sorted(s.state.zones["p1:graveyard"]) == sorted(first + second)
    assert sorted(s.state.zones["p1:hand"]) == sorted(set(hand) - set(first) - set(second))
    assert s.state.turn.number == 2  # the turn ended
    check(s)


def test_a_hand_of_520_with_a_maximum_of_260_discards_260(cards):
    """The maximum hand size itself past what one answer names: "keep 260" could not be answered either; the discard pages can."""
    s = huge_hand(cards, 2 * HAND, desk=True)
    hand = list(s.state.zones["p1:hand"])
    d = s.state.rules.decision
    assert d.min_choices == d.max_choices == MAX_OPTION_IDS and "Discard 260 cards" in d.prompt and "(260)" in d.prompt
    act(s, "p1", type="choose", decision_id=d.id, option_ids=hand[-MAX_OPTION_IDS:])
    d = s.state.rules.decision
    assert d.min_choices == d.max_choices == HAND - MAX_OPTION_IDS
    check(s)
    act(s, "p1", type="choose", decision_id=d.id, option_ids=hand[: HAND - MAX_OPTION_IDS])
    assert len(s.state.zones["p1:hand"]) == HAND and len(s.state.zones["p1:graveyard"]) == HAND
    assert s.state.turn.number == 2
    check(s)


def survivors_by_clock(s):
    for _ in range(4):
        d = s.state.rules.decision
        if d is None or d.player != "p1" or s.state.turn.number != 1:
            break
        answers = clock_defaults.answers(s.state, "p1", s.cards)
        assert answers and all(len(a["option_ids"]) <= MAX_OPTION_IDS for a in answers)
        act(s, "p1", **answers[0])
    assert s.state.turn.number == 2
    return list(s.state.zones["p1:hand"])


def test_the_turn_clock_the_test_opponent_and_the_bot_answer_it(cards):
    s = huge_hand(cards)
    d = s.state.rules.decision
    by_bot = [a for a in bot.decide(bot.observe(s.state, "p1", s.cards), s.cards) if a["type"] == "choose"]
    for answers in (clock_defaults.answers(s.state, "p1", s.cards), dummy.answers(d, state=s.state, info=s.cards), by_bot):
        assert answers and all(len(a["option_ids"]) <= MAX_OPTION_IDS for a in answers)
    hand = list(s.state.zones["p1:hand"])
    # the clock discards the oldest cards, as it does when the discard fits one answer: the newest seven stay
    assert survivors_by_clock(s) == hand[-7:]
    check(s)
    small = huge_hand(cards, 9)
    nine = list(small.state.zones["p1:hand"])
    assert survivors_by_clock(small) == nine[-7:]  # (the same default with one question)
    s = huge_hand(cards)
    for _ in range(4):
        if s.state.turn.number != 1:
            break
        act(s, "p1", **next(a for a in bot.decide(bot.observe(s.state, "p1", s.cards), s.cards) if a["type"] == "choose"))
    assert len(s.state.zones["p1:hand"]) == 7 and s.state.turn.number == 2
    check(s)


def test_a_player_who_leaves_between_the_pages_still_ends_their_turn(cards):
    """800.4a: a player who leaves makes no more choices; the cleanup goes on as it does when they leave during the one-answer discard
    (514.2, then the next player's turn: 514.3, nobody gets priority in it), not as the end of a resolution (priority in the cleanup step).
    Bob wants priority whenever he could get it (FULL CONTROL), so a priority given in the cleanup step would stop there."""
    s = huge_hand(cards, seats=3)
    act(s, "p2", type="set_prefs", full_control=True)
    d = s.state.rules.decision
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][:MAX_OPTION_IDS])
    assert s.state.rules.decision is not None and s.state.rules.decision.player == "p1"  # (the second page)
    act(s, "p1", type="concede")
    assert "p1" in s.state.rules.conceded
    assert s.state.rules.decision is None or s.state.rules.decision.player != "p1"
    assert s.state.turn.active_player == "p2" and s.state.turn.number == 2
    check(s)


def test_a_discard_answer_naming_no_card_makes_no_move(cards):
    """The discard step never builds a move of no cards (a move names at least one: ``Move.card_ids``)."""
    from app.game.rules_state import Decision
    from app.rules import engine
    from app.rules.plan import Plan

    s = huge_hand(cards, 9)
    plan = Plan(s.state, "p1", s.cards, None)
    d = Decision(id="x", player="p1", kind="choose_cards", prompt="", options=[], min_choices=0, max_choices=0,
                 resume={"step": "cleanup_discard"})
    plan.rules.decision = None
    engine._resume_cleanup_discard(plan, d, [])
    assert len(s.state.zones["p1:hand"]) == 9  # (nothing discarded; the cleanup went on)


def test_a_small_excess_still_asks_what_to_discard(cards):
    from tests.test_rules_wave9b_exile_permission import build
    from tests.test_rules_wave10b_static_forms import hand_after_cleanup

    s = build(cards)
    assert hand_after_cleanup(s, size=9) == 7
    check(s)
