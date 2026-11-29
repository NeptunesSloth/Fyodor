"""Cleanup with a hand far over the maximum hand size (514.1): the discard question stays answerable.

514.1: "if the active player's hand contains more cards than their maximum hand size (normally seven), they discard enough cards to
reduce their hand size to that number." An answer names at most 250 options (``Choose.option_ids``): with 260 cards in hand and a
maximum of seven, "discard 253" could never be answered, so the turn could never end. Past what one answer names, the question asks
for the cards to KEEP instead (exactly the maximum hand size): the rest are discarded, the same outcome as choosing those to discard.
Every scenario checks the replay and a save/load round trip, and that the turn clock and the test opponent can answer.
"""

from __future__ import annotations

from app.game import bot, clock_defaults, dummy
from app.game.actions import MAX_OPTION_IDS
from app.game.factory import PlayerSetup, new_game
from app.game.history import History
from app.game.session import GameSession
from tests.game_helpers import act, deck, enable
from tests.test_rules_effects import replay_matches
from tests.test_rules_wave9b_exile_permission import reloaded

HAND = 260


def huge_hand(cards):
    """Alice (no way out of the cleanup discard) holds 260 cards and passes her turn: the cleanup question waits."""
    alice = deck(cards, "Krenko, Mob Boss", [(HAND + 20, "Forest")])
    bob = deck(cards, "Atraxa, Praetors' Voice", [(10, "Island")])
    s = GameSession(enable(new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Bob", cards=bob)], shuffle=False)), cards=cards)
    act(s, "p1", type="pass_priority")  # → Alice's main phase
    while len(s.state.zones["p1:hand"]) < HAND:
        more = s.state.zones["p1:library"][: min(MAX_OPTION_IDS, HAND - len(s.state.zones["p1:hand"]))]
        act(s, "p1", type="move", card_ids=more, to={"zone": "hand"})
    assert len(s.state.zones["p1:hand"]) == HAND
    for _ in range(40):
        d = s.state.rules.decision
        if d is not None and (d.resume or {}).get("step") == "cleanup_discard":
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


def test_a_player_keeps_seven_of_260_and_discards_the_rest(cards):
    s = huge_hand(cards)
    d = s.state.rules.decision
    assert d.player == "p1" and d.kind == "choose_cards"
    assert d.min_choices == d.max_choices == 7 and d.min_choices <= MAX_OPTION_IDS
    assert "Keep 7" in d.prompt and "253" in d.prompt
    check(s)  # (a save with the question open)
    s = reloaded(s)
    hand = list(s.state.zones["p1:hand"])
    keep = hand[100:107]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=keep)
    assert sorted(s.state.zones["p1:hand"]) == sorted(keep)
    assert sorted(s.state.zones["p1:graveyard"]) == sorted(set(hand) - set(keep))
    assert s.state.turn.number == 2  # the turn ended
    check(s)


def test_the_turn_clock_the_test_opponent_and_the_bot_answer_it(cards):
    s = huge_hand(cards)
    d = s.state.rules.decision
    by_bot = [a for a in bot.decide(bot.observe(s.state, "p1", s.cards), s.cards) if a["type"] == "choose"]
    for answers in (clock_defaults.answers(s.state, "p1", s.cards), dummy.answers(d, state=s.state, info=s.cards), by_bot):
        assert answers and all(len(a["option_ids"]) <= MAX_OPTION_IDS for a in answers)
    act(s, "p1", **clock_defaults.answers(s.state, "p1", s.cards)[0])
    assert len(s.state.zones["p1:hand"]) == 7 and s.state.turn.number == 2
    check(s)
    s = huge_hand(cards)
    act(s, "p1", **next(a for a in bot.decide(bot.observe(s.state, "p1", s.cards), s.cards) if a["type"] == "choose"))
    assert len(s.state.zones["p1:hand"]) == 7 and s.state.turn.number == 2
    check(s)


def test_a_small_excess_still_asks_what_to_discard(cards):
    from tests.test_rules_wave9b_exile_permission import build
    from tests.test_rules_wave10b_static_forms import hand_after_cleanup

    s = build(cards)
    assert hand_after_cleanup(s, size=9) == 7
    check(s)
