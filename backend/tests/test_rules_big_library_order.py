"""Ordering more cards into a library than one answer can name (401.4), asked a page at a time.

401.4: cards put on the top or bottom of a library together are put there in the order their owner chooses. An answer names at most
250 options (``Choose.option_ids``): Mindmoil with a 260-card hand ("put the cards in your hand on the bottom of your library in any
order, then draw that many cards") asked one order question for all 260, which no answer could name (the decide() backstop refused the
cast). Past 250 the order is asked in pages (app/rules/answer_pages.py): choose the next 250, order them, then order the rest; the cards
then go to the bottom in one move, as before, and nobody else learns anything more. Every scenario checks the replay and a save/load
round trip, and that the turn clock and the test opponent can answer.
"""

from __future__ import annotations

import json

import pytest

from app.game import clock_defaults
from app.game.actions import MAX_OPTION_IDS
from app.game.history import History
from app.game.rules_state import DecisionOption
from app.rules import answer_pages
from app.rules.plan import Plan
from tests.game_helpers import act
from tests.test_rules_wave9b_exile_permission import reloaded
from tests.test_rules_wave25b_effects import EXTRA
from tests.wave9c_kit import build, check, mana, put, to_hand

HAND = 260


@pytest.fixture()
def card_db(settings):
    from app.cards.importer import build_database
    from tests.fixtures.cards import fixture_cards

    settings.ensure_dirs()
    build_database([*fixture_cards(), *EXTRA], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def mindmoil(cards):
    """Mindmoil out, 260 cards in Alice's hand besides the Probe Dummy she casts: the bottom order question waits."""
    s = build(cards, ["Mindmoil", "Probe Dummy"], forests=HAND + 300)
    put(s, "Mindmoil")
    cast_me = to_hand(s, "Probe Dummy")
    while len(s.state.zones["p1:hand"]) < HAND + 1:
        more = s.state.zones["p1:library"][: min(MAX_OPTION_IDS, HAND + 1 - len(s.state.zones["p1:hand"]))]
        act(s, "p1", type="move", card_ids=more, to={"zone": "hand"})
    hand = [c for c in s.state.zones["p1:hand"] if c != cast_me.id]
    mana(s, G=1)
    act(s, "p1", type="cast_spell", card_id=cast_me.id)
    return s, hand


def hidden_from_bob(s):
    seen = json.dumps(s.view("p2"))
    assert "Forest" not in seen  # (Alice's hand and library: no card named, no option shown)
    assert (s.view("p2")["rules"]["decision"] or {}).get("options") is None


def test_260_cards_are_ordered_in_pages_and_go_to_the_bottom_in_that_order(cards):
    s, hand = mindmoil(cards)
    library_before = list(s.state.zones["p1:library"])
    d = s.state.rules.decision
    assert d.player == "p1" and d.kind == "choose_cards" and d.min_choices == d.max_choices == MAX_OPTION_IDS
    assert {o.id for o in d.options} == set(hand)
    hidden_from_bob(s)
    first = hand[5:5 + MAX_OPTION_IDS]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=first)
    d = s.state.rules.decision
    assert d.kind == "order" and {o.id for o in d.options} == set(first) and d.min_choices == MAX_OPTION_IDS
    first_order = list(reversed(first))
    act(s, "p1", type="choose", decision_id=d.id, option_ids=first_order)
    d = s.state.rules.decision
    rest = [c for c in hand if c not in first]
    assert d.kind == "order" and {o.id for o in d.options} == set(rest) and len(rest) == HAND - MAX_OPTION_IDS
    hidden_from_bob(s)
    check(s)  # (a save between the pages)
    s = reloaded(s)
    act(s, "p1", type="choose", decision_id=d.id, option_ids=rest)
    whole = first_order + rest  # the first chosen ends up at the very bottom (401.4)
    library = s.state.zones["p1:library"]
    assert library[-HAND:] == list(reversed(whole))
    assert sorted(s.state.zones["p1:hand"]) == sorted(library_before[:HAND])  # ("then draw that many cards": 260)
    hidden_from_bob(s)
    check(s)
    assert reloaded(s).state.model_dump(mode="json") == s.state.model_dump(mode="json")
    assert History.from_dict(s.history.to_dict()).rebuild().model_dump(mode="json") == s.state.model_dump(mode="json")


def test_the_turn_clock_answers_every_page(cards):
    s, hand = mindmoil(cards)
    for _ in range(6):
        d = s.state.rules.decision
        if d is None or d.kind not in ("order", "choose_cards"):
            break
        answers = clock_defaults.answers(s.state, "p1", s.cards)
        assert answers and all(len(a["option_ids"]) <= MAX_OPTION_IDS for a in answers)
        act(s, "p1", **answers[0])
    assert set(hand) <= set(s.state.zones["p1:library"][-HAND:]) and len(s.state.zones["p1:hand"]) == HAND
    check(s)


@pytest.mark.parametrize("n,pages", [(251, 2), (500, 3), (501, 4)])
def test_page_arithmetic(cards, n, pages):
    """An order of n cards: select + order per full page of 250, then one order question for what is left (none for a lone card)."""
    s = build(cards)
    plan = Plan(s.state, "p1", s.cards, None)
    options = [DecisionOption(id=f"o{i}", label=f"Card {i}") for i in range(n)]
    got: list[list[str]] = []
    from app.rules.engine import RESUME

    RESUME["probe_done"] = lambda _plan, _d, chosen: got.append(chosen)
    try:
        answer_pages.order(plan, player="p1", prompt="Order", options=options, resume={"step": "probe_done"})
        asked = 0
        while plan.rules.decision is not None:
            d = plan.rules.decision
            assert d.min_choices <= MAX_OPTION_IDS
            ids = [o.id for o in d.options][: d.min_choices]
            ids = list(reversed(ids)) if d.kind == "order" else ids
            plan.rules.decision = None
            asked += 1
            RESUME[d.resume["step"]](plan, d, ids)
        assert asked == pages and len(got) == 1 and sorted(got[0]) == sorted(o.id for o in options)
    finally:
        RESUME.pop("probe_done", None)


# -- gaps G1 (review 4 I2) -- an order refused once its last page is in: asked again from the first page only when no order of the last page
# could be accepted (the order offered, and that order reversed, tried on a copy of the table) ----------------------------------------
def _bottom_refuses(s, monkeypatch, rule):
    """The real step the pages stand for (Mindmoil's bottom order), refusing the whole orders ``rule`` names (replay applies the recorded
    steps, so the refusal is only met while the answer is compiled)."""
    from app.game.errors import ActionError
    from app.rules import engine

    step = s.state.rules.decision.resume["request"]["final"]["step"]
    real = engine.RESUME[step]

    def refusing(plan, d, chosen):
        if rule(chosen):
            raise ActionError("That order can't be used")
        return real(plan, d, chosen)

    monkeypatch.setitem(engine.RESUME, step, refusing)


def _first_pages(s, hand):
    d = s.state.rules.decision
    first = hand[:MAX_OPTION_IDS]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=first)
    act(s, "p1", type="choose", decision_id=s.state.rules.decision.id, option_ids=first)
    return first, [o.id for o in s.state.rules.decision.options]


def test_an_order_page_another_order_mends_is_refused_plainly(cards, monkeypatch):
    from app.game.errors import ActionError

    s, hand = mindmoil(cards)
    rest = hand[MAX_OPTION_IDS:]
    _bottom_refuses(s, monkeypatch, lambda order: order[-1] == rest[-1])
    _first_pages(s, hand)
    page = s.state.rules.decision
    with pytest.raises(ActionError, match="order can't be used"):
        act(s, "p1", type="choose", decision_id=page.id, option_ids=rest)
    assert s.state.rules.decision.id == page.id and len(s.state.rules.decision.resume["request"]["done"]) == MAX_OPTION_IDS
    check(s)
    s = reloaded(s)
    act(s, "p1", type="choose", decision_id=page.id, option_ids=list(reversed(rest)))
    assert set(hand) <= set(s.state.zones["p1:library"][-HAND:])
    check(s)


def test_an_order_page_no_order_mends_asks_again_from_the_first_page(cards, monkeypatch):
    s, hand = mindmoil(cards)
    _bottom_refuses(s, monkeypatch, lambda order: order[0] == hand[0])
    _, rest = _first_pages(s, hand)
    act(s, "p1", type="choose", decision_id=s.state.rules.decision.id, option_ids=rest)
    d = s.state.rules.decision
    assert d.kind == "choose_cards" and d.resume["request"]["done"] == [] and "again" in d.prompt
    check(s)
    s = reloaded(s)
    act(s, "p1", type="choose", decision_id=d.id, option_ids=hand[1:MAX_OPTION_IDS + 1])
    act(s, "p1", type="choose", decision_id=s.state.rules.decision.id, option_ids=hand[1:MAX_OPTION_IDS + 1])
    act(s, "p1", type="choose", decision_id=s.state.rules.decision.id, option_ids=[o.id for o in s.state.rules.decision.options])
    assert set(hand) <= set(s.state.zones["p1:library"][-HAND:])
    check(s)
