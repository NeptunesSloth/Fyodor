"""-- gaps E -- an "up to" / "any number" question whose answer may name more options than one answer can (``Choose.option_ids``: at most
MAX_OPTION_IDS), asked a page at a time (app/rules/answer_pages.py ``choose``): "choose up to 250 more, or none to finish", until the
player chooses fewer than a full page, reaches the maximum, or no option is left. The site then runs once with the whole answer.

* Scapeshift (real Oracle text: "Sacrifice any number of lands. Search your library for up to that many land cards, put them onto the
  battlefield tapped, then shuffle.") with 300 lands: all 300 can be sacrificed (701.21a: one sacrifice of every land chosen), and 300 land
  cards found (701.23); fewer, or none, end the question early.
* Into the Fire ("Put any number of cards from your hand on the bottom of your library, then draw that many cards plus one.") with 300
  cards in hand.
* The turn clock, the target dummy and the test opponent always end the pages.
* decide() refuses an "up to" question past one answer that was not paged (it can't recur silently); at 250 or fewer, answer_pages.choose
  asks exactly the question decide asks.
Every scenario checks replay and a save/load round trip, also between pages.
"""

from __future__ import annotations

import pytest

from app.cards.importer import build_database
from app.game import bot, clock_defaults, dummy
from app.game.actions import MAX_OPTION_IDS
from app.game.errors import ActionError
from app.game.rules_state import PAGES_STEP, DecisionOption
from app.rules import answer_pages
from app.rules.plan import Plan, decide
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, check, mana, reloaded, to_hand

SCAPESHIFT = card("Scapeshift", set_code="tst", number="SS1", mana_cost="{2}{G}{G}", cmc=4.0, type_line="Sorcery",
                  oracle_text="Sacrifice any number of lands. Search your library for up to that many land cards, put them onto the "
                              "battlefield tapped, then shuffle.", colors=["G"], color_identity=["G"], keywords=[])
INTO_THE_FIRE = card("Into the Fire", set_code="tst", number="IF1", mana_cost="{2}{R}", cmc=3.0, type_line="Sorcery",
                     oracle_text="Choose one —\n• Into the Fire deals 2 damage to each creature, planeswalker, and battle.\n• Put any "
                                 "number of cards from your hand on the bottom of your library, then draw that many cards plus one.",
                     colors=["R"], color_identity=["R"], keywords=[])
LANDS = 300


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), SCAPESHIFT, INTO_THE_FIRE], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def _forests(s, zone="p1:library"):
    return [c for c in s.state.zones.get(zone, []) if s.state.cards[c].name == "Forest"]


def _move(s, ids, zone):
    for k in range(0, len(ids), MAX_OPTION_IDS):
        act(s, "p1", type="move", card_ids=ids[k:k + MAX_OPTION_IDS], to={"zone": zone, "player": "p1"})


def scapeshift(cards):
    """Alice: 300 Forests on the battlefield, 320 in her library; Scapeshift resolving, up to its sacrifice question."""
    s = build(cards, ["Scapeshift"], forests=LANDS + 320)
    _move(s, _forests(s)[:LANDS], "battlefield")
    mana(s, G=2, C=2)
    act(s, "p1", type="cast_spell", card_id=to_hand(s, "Scapeshift").id)
    _pass_to_question(s)
    return s


def _pass_to_question(s):
    for _ in range(6):
        if s.state.rules.decision is not None:
            return
        act(s, s.state.rules.priority, type="pass_priority")
    raise AssertionError("no question")


def _choose(s, ids):
    d = s.state.rules.decision
    act(s, d.player, type="choose", decision_id=d.id, option_ids=ids)


def _page(s, *, most, so_far=None):
    d = s.state.rules.decision
    assert d is not None and d.kind == "choose_cards" and (d.resume or {}).get("step") == PAGES_STEP
    assert d.min_choices == 0 and d.max_choices == most
    if so_far is not None:
        assert f"({so_far} of {LANDS} so far)" in d.prompt and "none to finish" in d.prompt
    return d


def _settle(s):
    for _ in range(10):
        if not s.state.zones.get("stack") or s.state.rules.decision is not None:
            return
        act(s, s.state.rules.priority, type="pass_priority")


def test_scapeshift_sacrifices_300_lands_and_finds_300(cards):
    s = scapeshift(cards)
    on_field = _forests(s, "p1:battlefield")
    d = _page(s, most=MAX_OPTION_IDS)
    assert d.prompt.startswith("Sacrifice up to 300") and len(d.options) == LANDS
    _choose(s, on_field[:MAX_OPTION_IDS])
    d = _page(s, most=LANDS - MAX_OPTION_IDS, so_far=MAX_OPTION_IDS)
    assert {o.id for o in d.options} == set(on_field[MAX_OPTION_IDS:])  # (among the lands not chosen yet)
    assert len(_forests(s, "p1:battlefield")) == LANDS  # (nothing is sacrificed until the whole answer is given)
    check(s)  # (a save between the pages)
    s = reloaded(s)
    moves = len(s.history.actions)
    _choose(s, on_field[MAX_OPTION_IDS:])
    assert all(s.state.cards[c].zone == "p1:graveyard" for c in on_field)
    # the search: "up to that many" (300) land cards, again a page at a time
    d = _page(s, most=MAX_OPTION_IDS)
    assert d.prompt.startswith("Search your library") and len([o for o in d.options if o.group != "seen"]) == 320
    found = [o.id for o in d.options if o.group != "seen"]
    _choose(s, found[:MAX_OPTION_IDS])
    _page(s, most=LANDS - MAX_OPTION_IDS)
    check(s)
    _choose(s, found[MAX_OPTION_IDS:LANDS])
    _settle(s)
    field = _forests(s, "p1:battlefield")
    assert sorted(field) == sorted(found[:LANDS]) and all(s.state.cards[c].tapped for c in field)
    assert len(s.history.actions) > moves
    check(s)


def test_fewer_than_a_full_page_ends_the_question(cards):
    s = scapeshift(cards)
    on_field = _forests(s, "p1:battlefield")
    _choose(s, on_field[:100])
    assert sum(s.state.cards[c].zone == "p1:graveyard" for c in on_field) == 100
    d = s.state.rules.decision  # (the search for up to 100: one question, as before)
    assert d is not None and (d.resume or {}).get("step") != PAGES_STEP and d.max_choices == 100
    check(s)


def test_a_full_page_then_none_sacrifices_that_page(cards):
    s = scapeshift(cards)
    on_field = _forests(s, "p1:battlefield")
    _choose(s, on_field[:MAX_OPTION_IDS])
    _choose(s, [])
    assert sum(s.state.cards[c].zone == "p1:graveyard" for c in on_field) == MAX_OPTION_IDS
    check(s)


def _ends(s, answer) -> int:
    """Answer the sacrifice pages with ``answer`` until they end; how many pages it took."""
    pages = 0
    while (d := s.state.rules.decision) is not None and (d.resume or {}).get("step") == PAGES_STEP and d.prompt.startswith("Sacrifice"):
        pages += 1
        assert pages <= 3, "the pages never end"
        for payload in answer(s, d):
            try:
                act(s, "p1", **payload)
                break
            except ActionError:
                continue
        else:
            raise AssertionError("no answer accepted")
    return pages


@pytest.mark.parametrize("who", ["clock", "dummy", "bot", "full pages"])
def test_the_clock_the_dummy_and_the_test_opponent_end_the_pages(cards, who):
    s = scapeshift(cards)
    answers = {
        "clock": lambda s, d: clock_defaults.answers(s.state, "p1", s.cards),
        "dummy": lambda s, d: dummy.answers(d, state=s.state, info=s.cards),
        "bot": lambda s, d: bot.decide(bot.observe(s.state, "p1", s.cards), s.cards, {}),
        "full pages": lambda s, d: [{"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options][:d.max_choices]}],
    }[who]
    pages = _ends(s, answers)
    gone = sum(s.state.cards[c].zone == "p1:graveyard" for c in s.state.cards if s.state.cards[c].name == "Forest")
    if who == "full pages":
        assert pages == 2 and gone == LANDS  # (it stops at the maximum)
    else:
        assert pages == 1 and gone == 0  # (none: "done")
    check(s)


def test_into_the_fire_puts_300_cards_from_hand_on_the_bottom(cards):
    s = build(cards, ["Into the Fire"], forests=700)
    _move(s, _forests(s)[:LANDS], "hand")
    in_hand = len(s.state.zones["p1:hand"])
    assert in_hand >= LANDS
    mana(s, R=1, C=2)
    act(s, "p1", type="cast_spell", card_id=to_hand(s, "Into the Fire").id, modes=[1])
    _pass_to_question(s)
    d = _page(s, most=MAX_OPTION_IDS)
    assert d.prompt.startswith("Put any number of cards from your hand")
    picked = [o.id for o in d.options]
    _choose(s, picked[:MAX_OPTION_IDS])
    d = s.state.rules.decision
    rest = [o.id for o in d.options][:d.max_choices]
    _choose(s, rest)
    chosen = picked[:MAX_OPTION_IDS] + rest
    for _ in range(10):  # (then their order on the bottom, a page at a time: answer_pages.order)
        d = s.state.rules.decision
        if d is None:
            break
        _choose(s, [o.id for o in d.options][:d.max_choices])
    _settle(s)
    assert all(s.state.cards[c].zone == "p1:library" for c in chosen)
    assert len(chosen) == LANDS and len(s.state.zones["p1:hand"]) == in_hand - LANDS + LANDS + 1  # ("then draw that many cards plus one")
    check(s)


# -- the backstop and the unchanged question --------------------------------------------------------------------------------------
def _opts(n):
    return [DecisionOption(id=f"o{i}", label=f"Option {i}") for i in range(n)]


def test_decide_refuses_an_unpaged_up_to_question_past_one_answer(cards):
    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)
    with pytest.raises(ActionError, match="more than one answer can name"):
        decide(plan, player="p1", kind="choose_cards", prompt="Choose", options=_opts(MAX_OPTION_IDS + 10), min_choices=0,
               max_choices=MAX_OPTION_IDS + 10, resume={"step": "x"})
    decide(plan, player="p1", kind="choose_cards", prompt="Choose", options=_opts(MAX_OPTION_IDS), min_choices=0,
           max_choices=MAX_OPTION_IDS + 10, resume={"step": "x"})  # (no answer can name more options than there are)


@pytest.mark.parametrize("n,most", [(MAX_OPTION_IDS, MAX_OPTION_IDS), (40, 300), (3, 2)])
def test_up_to_250_choose_asks_exactly_what_decide_asks(cards, n, most):
    s = build(cards)
    shown = []
    for ask in (decide, answer_pages.choose):
        plan = Plan(s.state, "p1", cards, None)
        ask(plan, player="p1", kind="choose_cards", prompt="Choose up to some", options=_opts(n), min_choices=0, max_choices=most,
            resume={"step": "x", "ctx": {"controller": "p1"}}, display={"kind": "k"}, memory_key="m", memory_context="c")
        shown.append(plan.rules.decision.model_dump(mode="json", exclude={"id"}))
    assert shown[0] == shown[1]
