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
from app.game import autoseat, bot, clock_defaults, dummy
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
    build_database([*fixture_cards(), SCAPESHIFT, INTO_THE_FIRE, PROTEAN_HULK, ORNITHOPTER], settings.cards_db_path, meta={"bulk_type": "test"})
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



# -- gaps F (review I1) -- a page that already breaks the whole answer's rule is refused at once; a whole answer refused only when the last
# page is in is asked again from the first page: never a question no answer can satisfy -------------------------------------------------
PROTEAN_HULK = card("Protean Hulk", set_code="tst", number="GF1", mana_cost="{5}{G}{G}", cmc=7.0, type_line="Creature — Beast",
                    oracle_text="When this creature dies, search your library for any number of creature cards with total mana value 6 or "
                                "less, put them onto the battlefield, then shuffle.", power="6", toughness="6", colors=["G"],
                    color_identity=["G"], keywords=[])
ORNITHOPTER = card("Ornithopter", set_code="tst", number="GF2", mana_cost="{0}", cmc=0.0, type_line="Artifact Creature — Thopter",
                   oracle_text="Flying", power="0", toughness="2", colors=[], color_identity=[], keywords=["Flying"])
THOPTERS = 300


def hulk_dies(cards):
    """Alice's Protean Hulk dies with 300 Ornithopters (mana value 0) and 4 Grizzly Bears (2 each) in her library: its search is asked a
    page at a time ("any number of creature cards with total mana value 6 or less")."""
    from app.game.factory import PlayerSetup, new_game
    from app.game.session import GameSession
    from tests.game_helpers import deck, enable

    alice = deck(cards, "Krenko, Mob Boss", [(1, "Protean Hulk"), (THOPTERS, "Ornithopter"), (4, "Grizzly Bears"), (10, "Forest")])
    bob = deck(cards, "Atraxa, Praetors' Voice", [(10, "Island")])
    s = GameSession(enable(new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Bob", cards=bob)], shuffle=False)), cards=cards)
    act(s, "p1", type="pass_priority")
    hulk = next(c for c in s.state.cards.values() if c.name == "Protean Hulk")
    act(s, "p1", type="move", card_ids=[hulk.id], to={"player": "p1", "zone": "battlefield"})
    act(s, "p1", type="set_damage", card_ids=[hulk.id], value=20)
    _pass_to_question(s)
    return s


def _named(s, d, name):
    return [o.id for o in d.options if o.group != "seen" and s.state.cards[o.id].name == name]


def test_a_page_over_the_total_mana_value_is_refused_at_once(cards):
    s = hulk_dies(cards)
    d = s.state.rules.decision
    assert (d.resume or {}).get("step") == PAGES_STEP and d.max_choices == MAX_OPTION_IDS and d.prompt.startswith("Search your library")
    thopters, bears = _named(s, d, "Ornithopter"), _named(s, d, "Grizzly Bears")
    assert len(thopters) >= THOPTERS - 7 and len(bears) == 4
    with pytest.raises(ActionError, match="total mana value 6 or less"):  # (4 Bears: 8; refused now, while it can still be answered again)
        _choose(s, [*bears, *thopters[:MAX_OPTION_IDS - 4]])
    assert s.state.rules.decision.id == d.id
    _choose(s, thopters[:MAX_OPTION_IDS])
    check(s)
    s = reloaded(s)  # (a save between the pages)
    with pytest.raises(ActionError, match="total mana value 6 or less"):
        _choose(s, bears)
    _choose(s, [*thopters[MAX_OPTION_IDS:], *bears[:3]])  # (6: the whole answer is in)
    _settle(s)
    field = [c for c in s.state.zones["p1:battlefield"] if s.state.cards[c].name in ("Ornithopter", "Grizzly Bears")]
    assert len(field) == len(thopters) + 3
    check(s)


def test_the_clock_ends_a_page_after_a_legal_first_page(cards):
    s = hulk_dies(cards)
    d = s.state.rules.decision
    _choose(s, _named(s, d, "Ornithopter")[:MAX_OPTION_IDS])
    for payload in clock_defaults.answers(s.state, "p1", s.cards):
        try:
            act(s, "p1", **payload)
            break
        except ActionError:
            continue
    else:
        raise AssertionError("no answer of the clock accepted")
    _settle(s)
    assert sum(s.state.cards[c].name == "Ornithopter" for c in s.state.zones["p1:battlefield"]) == MAX_OPTION_IDS
    check(s)


def test_pages_already_taken_that_break_the_rule_are_asked_again(cards):
    """(an answer kept from before the check existed, or one it could not see: the pages taken are dropped, never a dead end)"""
    s = hulk_dies(cards)
    d = s.state.rules.decision
    thopters, bears = _named(s, d, "Ornithopter"), _named(s, d, "Grizzly Bears")
    _choose(s, thopters[:MAX_OPTION_IDS])
    page = s.state.rules.decision
    page.resume["request"]["done"] = [*bears, *thopters[:MAX_OPTION_IDS - 4]]  # (8 already: no answer to this page could be accepted)
    _choose(s, [])
    d = s.state.rules.decision
    assert d is not None and d.resume["step"] == PAGES_STEP and d.resume["request"]["done"] == []
    assert "total mana value 6 or less" in d.prompt and "again" in d.prompt and d.max_choices == MAX_OPTION_IDS


def _refuses_odd(plan, d, chosen):
    """A step whose rule only the whole answer shows (an even number of picks): no page can tell."""
    if len(chosen) % 2:
        raise ActionError("Choose an even number of options")
    CHOSE.append(len(chosen))


CHOSE: list[int] = []  # (how many each accepted whole answer named)


def _refuses_o0(plan, d, chosen):
    """-- gaps G1 -- a step whose rule no last page can mend once a page with o0 is taken."""
    if "o0" in chosen:
        raise ActionError("Leave o0 out")
    CHOSE.append(len(chosen))


def _asked(s, cards, monkeypatch, *, least=0, most=300, n=320, step="gaps_f_even", site=_refuses_odd):
    from app.rules import engine

    monkeypatch.setitem(engine.RESUME, step, site)
    CHOSE.clear()
    plan = Plan(s.state, "p1", cards, None)
    answer_pages.choose(plan, player="p1", kind="choose_cards", prompt="Choose some", options=_opts(n), min_choices=least,
                        max_choices=most, resume={"step": step})
    s.state.rules.decision, s.state.rules.priority = plan.rules.decision, None
    return plan


def _last_note(s):
    return f"chose {CHOSE[-1]}"


def test_a_whole_answer_refused_after_the_last_page_is_asked_again_from_the_first(cards, monkeypatch):
    s = build(cards)
    _asked(s, cards, monkeypatch, site=_refuses_o0)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    _choose(s, ["o260"])  # (none would be refused too: the pages already taken can't be changed, so they are dropped)
    d = s.state.rules.decision
    assert d is not None and d.resume["step"] == PAGES_STEP and d.resume["request"]["done"] == []
    assert len(d.options) == 320 and d.max_choices == MAX_OPTION_IDS
    assert d.prompt.startswith("Leave o0 out") and "again" in d.prompt
    _choose(s, [f"o{i}" for i in range(1, MAX_OPTION_IDS + 1)])
    assert "Leave o0" not in s.state.rules.decision.prompt  # (the refusal is said once)
    _choose(s, ["o260", "o261"])
    assert s.state.rules.decision is None and _last_note(s) == "chose 252"


def test_an_odd_whole_answer_a_smaller_last_page_mends_is_refused_plainly(cards, monkeypatch):
    """-- gaps G1 (review 4 I2) -- 250 then 1 is odd, but 250 then none is not: the page is answered again, the first page kept."""
    s = build(cards)
    _asked(s, cards, monkeypatch)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    page = s.state.rules.decision
    with pytest.raises(ActionError, match="even number"):
        _choose(s, ["o260"])
    assert s.state.rules.decision.id == page.id and len(page.resume["request"]["done"]) == MAX_OPTION_IDS
    _choose(s, ["o260", "o261"])
    assert s.state.rules.decision is None and _last_note(s) == "chose 252"


@pytest.mark.parametrize("who", ["clock", "dummy", "bot"])
def test_the_server_seats_answer_a_page_asked_again(cards, monkeypatch, who):
    s = build(cards)
    _asked(s, cards, monkeypatch, site=_refuses_o0)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    _choose(s, ["o260"])
    d = s.state.rules.decision
    assert d.resume["request"]["done"] == []
    tries = {"clock": lambda: clock_defaults.answers(s.state, "p1", s.cards),
             "dummy": lambda: dummy.answers(d, state=s.state, info=s.cards),
             "bot": lambda: bot.decide(bot.observe(s.state, "p1", s.cards), s.cards, {})}[who]()
    for payload in tries:
        try:
            act(s, "p1", **payload)
            break
        except ActionError:
            continue
    else:
        raise AssertionError("no answer accepted")
    assert s.state.rules.decision is None or s.state.rules.decision.id != d.id


def test_the_dummy_never_loops_on_a_question_of_at_least_260_no_last_page_mends(cards, monkeypatch):
    """-- gaps G1 (review 4 M1) -- min 260: the dummy's first page (o0 … o249) always breaks the rule. The question is asked again once; the
    same whole answer again is refused plainly and the dummy stops (the table decides): no endless loop, no endless history."""
    s = build(cards)
    _asked(s, cards, monkeypatch, least=260, site=_refuses_o0)
    accepted = 0
    for _ in range(12):
        d = s.state.rules.decision
        if d is None:
            break
        for payload in dummy.answers(d, state=s.state, info=s.cards):
            try:
                act(s, "p1", **payload)
                accepted += 1
                break
            except ActionError:
                continue
        else:
            break
    assert accepted == 3 and s.state.rules.decision is not None  # (page 1, page 2 asked again, page 1 again; then refused)
    assert s.state.rules.decision.resume["request"]["restarts"] == 1


# -- gaps F (review M3) -- a paged question with a minimum: no page asks for less than the minimum still needs ---------------------------
def test_a_paged_question_with_a_minimum_asks_for_what_is_still_needed(cards, monkeypatch):
    s = build(cards)
    _asked(s, cards, monkeypatch, least=260)
    d = s.state.rules.decision
    assert d.min_choices == d.max_choices == MAX_OPTION_IDS
    with pytest.raises(ActionError):
        _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS - 1)])
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    d = s.state.rules.decision
    assert (d.min_choices, d.max_choices) == (10, 50) and "none to finish" not in d.prompt
    with pytest.raises(ActionError):
        _choose(s, [])
    with pytest.raises(ActionError):
        _choose(s, [f"o{i}" for i in range(250, 259)])
    _choose(s, [f"o{i}" for i in range(250, 260)])
    assert s.state.rules.decision is None and _last_note(s) == "chose 260"



# -- gaps F (review M1, M2) -- what a page stands for: the zero-modes lock and a cancellable announcement ------------------------------
@pytest.mark.parametrize("how", ["choose", "pick", "order"])
def test_the_zero_modes_lock_is_kept_through_the_pages(cards, how):
    from app.game.rules_state import whole_decision

    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)
    plan.locked_zero_modes = "spell-oid"
    if how == "choose":
        answer_pages.choose(plan, player="p1", kind="choose_cards", prompt="Pay", options=_opts(300), min_choices=0, max_choices=300,
                            resume={"step": "payment_sources"})
    elif how == "pick":
        answer_pages.pick(plan, player="p1", prompt="Pay", options=_opts(300), n=300, resume={"step": "payment_sources"})
    else:
        answer_pages.order(plan, player="p1", prompt="Order", options=_opts(300), resume={"step": "payment_sources"})
    d = plan.rules.decision
    assert d.resume["step"] == PAGES_STEP and whole_decision(d).resume["zero_modes_object"] == "spell-oid"


def test_a_page_of_a_cancellable_announcement_can_be_cancelled(cards, monkeypatch):
    from app.game import rules_state
    from app.rules import engine

    got = []
    monkeypatch.setattr(rules_state, "CANCELLABLE_STEPS", (*rules_state.CANCELLABLE_STEPS, "gaps_f_cancel"))
    monkeypatch.setitem(engine.RESUME, "gaps_f_cancel", lambda plan, d, chosen: got.append(list(chosen)))
    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)
    answer_pages.choose(plan, player="p1", kind="choose_cards", prompt="Choose targets", options=_opts(300), min_choices=0,
                        max_choices=300, resume={"step": "gaps_f_cancel"})
    s.state.rules.decision, s.state.rules.priority = plan.rules.decision, None
    assert rules_state.cancelable(s.state.rules.decision)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    assert rules_state.cancelable(s.state.rules.decision)
    _choose(s, ["cancel"])
    assert got == [["cancel"]]


# -- gaps G1 (review 4 I2) -- a whole answer refused once its last page is in is asked again from the first page only when no answer to the
# last page could be accepted (the smallest answer that page allows, tried on a copy of the table); otherwise the refusal is plain and the
# pages already taken are kept -----------------------------------------------------------------------------------------------------
def _site_refuses(s, monkeypatch, rule, message="That whole answer can't be accepted"):
    """The real step the pages stand for (Scapeshift's sacrifice), refusing the whole answers ``rule`` names. (Replay applies the recorded
    steps, so the refusal is only ever met while the answer is compiled.)"""
    from app.rules import engine

    step = s.state.rules.decision.resume["request"]["final"]["step"]
    real = engine.RESUME[step]

    def refusing(plan, d, chosen):
        if rule(chosen):
            raise ActionError(message)
        return real(plan, d, chosen)

    monkeypatch.setitem(engine.RESUME, step, refusing)


def test_a_last_page_another_answer_mends_is_refused_plainly_and_the_pages_are_kept(cards, monkeypatch):
    s = scapeshift(cards)
    on_field = _forests(s, "p1:battlefield")
    _site_refuses(s, monkeypatch, lambda chosen: len(chosen) % 2 == 1, "Sacrifice an even number of lands")
    _choose(s, on_field[:MAX_OPTION_IDS])
    page = s.state.rules.decision
    with pytest.raises(ActionError, match="even number"):  # (251: none, 250, would be accepted: the player answers this page again)
        _choose(s, on_field[MAX_OPTION_IDS:MAX_OPTION_IDS + 1])
    d = s.state.rules.decision
    assert d.id == page.id and d.resume["request"]["done"] == on_field[:MAX_OPTION_IDS] and "again" not in d.prompt
    check(s)
    s = reloaded(s)  # (a save on the page refused)
    _choose(s, on_field[MAX_OPTION_IDS:MAX_OPTION_IDS + 2])
    assert sum(s.state.cards[c].zone == "p1:graveyard" for c in on_field) == MAX_OPTION_IDS + 2
    check(s)


def test_a_last_page_no_answer_mends_asks_again_from_the_first_page(cards, monkeypatch):
    s = scapeshift(cards)
    on_field = _forests(s, "p1:battlefield")
    _site_refuses(s, monkeypatch, lambda chosen: on_field[0] in chosen, "Keep the first Forest")
    _choose(s, on_field[:MAX_OPTION_IDS])
    _choose(s, on_field[MAX_OPTION_IDS:MAX_OPTION_IDS + 1])  # (none would be refused too: the first page already has the first Forest)
    d = s.state.rules.decision
    assert d.resume["step"] == PAGES_STEP and d.resume["request"]["done"] == [] and d.prompt.startswith("Keep the first Forest")
    assert d.resume["request"]["restarts"] == 1
    check(s)
    s = reloaded(s)
    _choose(s, on_field[1:MAX_OPTION_IDS + 1])
    _choose(s, [])
    assert sum(s.state.cards[c].zone == "p1:graveyard" for c in on_field) == MAX_OPTION_IDS and s.state.cards[on_field[0]].zone == "p1:battlefield"
    check(s)


# -- gaps G1 (review 4 notes) -- what a page stands for is read without building the whole question; a refused first attempt's randomness
# doesn't make the action "random" for quick undo ------------------------------------------------------------------------------------
def test_cancelable_reads_a_page_without_building_the_whole_question(cards, monkeypatch):
    from app.game import rules_state

    monkeypatch.setattr(rules_state, "CANCELLABLE_STEPS", (*rules_state.CANCELLABLE_STEPS, "gaps_f_cancel"))
    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)
    answer_pages.choose(plan, player="p1", kind="choose_cards", prompt="Choose targets", options=_opts(300), min_choices=0,
                        max_choices=300, resume={"step": "gaps_f_cancel"})
    page = plan.rules.decision

    def built(*_a, **_k):
        raise AssertionError("the whole question was built")

    monkeypatch.setattr(rules_state, "paged_question", built)
    assert rules_state.cancelable(page)
    plan.rules.decision.resume["request"]["final"]["step"] = "not_cancellable"
    assert not rules_state.cancelable(page)


def test_a_refused_first_attempt_does_not_make_the_answer_random(cards, monkeypatch):
    def rolls_then_refuses(plan, d, chosen):
        plan.rng.random()  # (the refused attempt draws a random number; nothing it did is kept)
        _refuses_o0(plan, d, chosen)

    s = build(cards)
    _asked(s, cards, monkeypatch, site=rolls_then_refuses)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    _choose(s, ["o260"])
    assert s.state.rules.decision.resume["request"]["done"] == []  # (asked again from the first page)
    assert s.history.actions[-1].shown != "random"


# -- gaps H (review 5 I1) -- answers the server gives (the dummy, through dummy.with_clock as the session sends them; the test opponent; the turn
# clock) that alternate between refused whole answers never restart a paged question for ever: every whole answer refused is remembered (a bounded
# list of digests, the same set in any order being the same answer for "up to" and pick pages), and a seat the server plays for is refused plainly
# after AUTO_RESTARTS restarts -----------------------------------------------------------------------------------------------------------------
def _asked_of(s, cards, monkeypatch, player, *, mode="upto", least=250, n=320, most=300, decider=None):
    from app.rules import engine

    monkeypatch.setitem(engine.RESUME, "gaps_h_o0", _refuses_o0)
    CHOSE.clear()
    plan = Plan(s.state, player, cards, None)
    if mode == "pick":
        answer_pages.pick(plan, player=player, prompt="Choose some", options=_opts(n), n=least, resume={"step": "gaps_h_o0"})
    else:
        answer_pages.choose(plan, player=player, kind="choose_cards", prompt="Choose some", options=_opts(n), min_choices=least,
                            max_choices=most, resume={"step": "gaps_h_o0"}, decider=decider)
    s.state.rules.decision, s.state.rules.priority = plan.rules.decision, None


def _answered_as(s, pid, tries, *, rounds=200, perform=None):
    """Answer ``pid``'s questions with ``tries`` (the first accepted is the answer) until none is accepted; how many were accepted."""
    accepted = 0
    for _ in range(rounds):
        d = s.state.rules.decision
        if d is None or d.player != pid:
            return accepted
        for payload in tries(s, d):
            try:
                (perform or (lambda p: act(s, pid, **p)))(payload)
                accepted += 1
                break
            except ActionError:
                continue
        else:
            return accepted
    raise AssertionError(f"still answering after {rounds} answers")


def _dummy_tries(pid):
    return lambda s, d: dummy.with_clock(dummy.answers(d, state=s.state, info=s.cards), s.state, pid, s.cards)


@pytest.mark.parametrize(("mode", "least"), [("upto", 250), ("upto", 251), ("pick", 251)])
def test_alternating_server_answers_never_restart_a_paged_question_for_ever(cards, monkeypatch, mode, least):
    """The reviewer's scenario: page 1 (o0 … o249, which no last page mends) then a small last page. Each answer the dummy and the clock try
    makes a different whole answer, and each was asked again from the first page whenever it differed from the last one refused."""
    s = build(cards)
    _asked_of(s, cards, monkeypatch, "p1", mode=mode, least=least)
    accepted = _answered_as(s, "p1", _dummy_tries("p1"))
    d = s.state.rules.decision
    assert d is not None and d.resume["step"] == PAGES_STEP  # (no answer of theirs is accepted: the table decides)
    request = d.resume["request"]
    assert accepted <= 2 * (len(request["refused_digests"]) + 1) and len(request["refused_digests"]) <= answer_pages.REFUSED_KEPT
    assert accepted < 40
    check(s)


def test_the_same_set_in_another_order_is_the_same_refused_answer(cards, monkeypatch):
    s = build(cards)
    _asked_of(s, cards, monkeypatch, "p1", least=0)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    _choose(s, ["o260", "o261"])  # (refused, no last page mends it: asked again from the first page)
    assert s.state.rules.decision.resume["request"]["restarts"] == 1
    _choose(s, [f"o{i}" for i in reversed(range(MAX_OPTION_IDS))])
    with pytest.raises(ActionError, match="Leave o0 out"):
        _choose(s, ["o261", "o260"])  # (the same whole answer: refused plainly, never asked again once more)
    d = s.state.rules.decision
    assert d.resume["request"]["restarts"] == 1 and len(d.resume["request"]["done"]) == MAX_OPTION_IDS
    _choose(s, ["o262"])  # (a person may still try another whole answer: asked again)
    assert s.state.rules.decision.resume["request"]["restarts"] == 2
    check(s)
    s = reloaded(s)  # (the refused answers kept with the question survive a save)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    with pytest.raises(ActionError, match="Leave o0 out"):
        _choose(s, ["o262"])  # (refused before the save: refused plainly after it)
    _choose(s, ["o263"])  # (a new one: asked again)
    assert s.state.rules.decision.resume["request"]["restarts"] == 3
    check(s)


def _seated(cards, seat):
    """wave9c_kit.build's table, Bob the target dummy or the test opponent from the start (as the table is made: replay starts there)."""
    from app.game.factory import PlayerSetup, new_game
    from app.game.session import GameSession
    from tests.game_helpers import deck, enable

    alice = deck(cards, "Krenko, Mob Boss", [(9, "Forest")])
    bob = deck(cards, "Atraxa, Praetors' Voice", [(10, "Island")])
    state = enable(new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Bob", cards=bob)], shuffle=False))
    if seat == "dummy":
        state.players["p2"].dummy = True
    elif seat == "bot":
        state.players["p2"].bot = "simple"
    s = GameSession(state, cards=cards)
    act(s, "p1", type="pass_priority")
    return s


@pytest.mark.parametrize("seat", ["dummy", "bot", "clock"])
def test_a_seat_the_server_answers_for_stops_after_the_restart_cap(cards, monkeypatch, seat):
    s = _seated(cards, seat)
    pid = "p1" if seat == "clock" else "p2"
    _asked_of(s, cards, monkeypatch, pid, mode="pick", least=251)
    start = len(s.history.actions)
    if seat == "dummy":
        s._answer_for_dummy()
    elif seat == "bot":
        for _ in range(200):
            if bot.step(s) is None:
                break
        else:
            raise AssertionError("the test opponent never stops")
    else:
        def clock(payload):
            with answer_pages.automatic():  # (as turn_clock_driver.tick sends them)
                act(s, pid, **payload)

        _answered_as(s, pid, lambda s, d: clock_defaults.answers(s.state, pid, s.cards), perform=clock)
    d = s.state.rules.decision
    assert d is not None and d.player == pid and d.resume["request"]["restarts"] == answer_pages.AUTO_RESTARTS
    assert len(s.history.actions) - start <= 2 * (answer_pages.AUTO_RESTARTS + 1)
    check(s)


# -- gaps H (review 5 m1) -- a last page another answer would mend is refused plainly; the server's seats then send the answer the trial found
# (answer_pages.Mendable.answer) instead of giving up: the page's last options, which neither the dummy nor the clock would try --------------------
def _needs_o319(plan, d, chosen):
    if "o319" not in chosen:
        raise ActionError("Choose o319")
    CHOSE.append(len(chosen))


def _asked_o319(s, cards, monkeypatch, player):
    from app.rules import engine

    monkeypatch.setitem(engine.RESUME, "gaps_h_o319", _needs_o319)
    CHOSE.clear()
    plan = Plan(s.state, player, cards, None)
    answer_pages.pick(plan, player=player, prompt="Choose some", options=_opts(320), n=260, resume={"step": "gaps_h_o319"})
    s.state.rules.decision, s.state.rules.priority = plan.rules.decision, None


@pytest.mark.parametrize("seat", ["dummy", "bot"])
def test_a_seat_the_server_answers_for_sends_the_answer_that_mends_the_last_page(cards, monkeypatch, seat):
    s = _seated(cards, seat)
    _asked_o319(s, cards, monkeypatch, "p2")
    if seat == "dummy":
        s._answer_for_dummy()
    else:
        for _ in range(10):
            if bot.step(s) is None:
                break
    d = s.state.rules.decision
    assert (d is None or d.resume.get("step") != PAGES_STEP) and CHOSE[-1] == 260  # (the first 250, then o310 … o319; the trial ran it too)
    check(s)


def test_the_refusal_names_the_answer_only_to_the_server(cards, monkeypatch):
    s = build(cards)
    _asked_o319(s, cards, monkeypatch, "p1")
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    with pytest.raises(answer_pages.Mendable) as refused:
        _choose(s, [f"o{i}" for i in range(250, 260)])
    assert str(refused.value) == "Choose o319" and refused.value.answer == [f"o{i}" for i in range(310, 320)]


# -- gaps H (review 5 m2) -- a refusal while choosing the next cards of a big order (the "select" page) keeps its whole answer too, so the same
# answers again are refused plainly instead of asking the question again from its first page for ever ------------------------------------------
def test_a_refused_select_page_is_kept_like_any_other(cards, monkeypatch):
    from app.rules import engine

    real = answer_pages._order

    def refusing(plan, request, ctx, options):  # (a select page whose next order can't be asked, once a page is taken: the stand-in refusal)
        if request["done"]:
            raise ActionError("Those can't come next")
        return real(plan, request, ctx, options)

    monkeypatch.setattr(answer_pages, "_order", refusing)
    monkeypatch.setitem(engine.RESUME, "gaps_h_order", lambda plan, d, chosen: CHOSE.append(len(chosen)))
    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)
    answer_pages.order(plan, player="p1", prompt="Order them", options=_opts(520), resume={"step": "gaps_h_order"})
    s.state.rules.decision, s.state.rules.priority = plan.rules.decision, None

    def round_(start=MAX_OPTION_IDS):
        _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])  # (the next 250)
        _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])  # (their order)
        _choose(s, [f"o{i}" for i in range(start, start + MAX_OPTION_IDS)])  # (the next 250: refused)

    round_()
    d = s.state.rules.decision
    assert d.resume["request"]["done"] == [] and d.resume["request"]["restarts"] == 1 and d.prompt.startswith("Those can't come next")
    with pytest.raises(ActionError, match="Those can't come next"):
        round_()  # (the same whole answer: refused plainly)
    assert s.state.rules.decision.resume["request"]["restarts"] == 1
    d = s.state.rules.decision  # (the select page refused plainly: answered again, the order given kept)
    assert d.resume["stage"] == "select" and len(d.resume["request"]["done"]) == MAX_OPTION_IDS
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS + 10, 2 * MAX_OPTION_IDS + 10)])  # (other cards next: a new whole answer, asked again)
    assert s.state.rules.decision.resume["request"]["restarts"] == 2
    check(s)


# -- gaps H (review 5 m4) -- a trial answer that fails with an engine error (not a refusal) is logged; it still counts as "not that answer" ------
def test_a_trial_that_fails_is_logged_and_the_question_asked_again(cards, monkeypatch, caplog):
    import logging

    def odd_or_broken(plan, d, chosen):
        if len(chosen) % 2:
            raise ActionError("Choose an even number of options")
        if len(chosen) == MAX_OPTION_IDS:
            raise RuntimeError("a rules engine bug")  # (only the trial, none, gets here)
        CHOSE.append(len(chosen))

    s = build(cards)
    _asked(s, cards, monkeypatch, site=odd_or_broken)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    with caplog.at_level(logging.ERROR, logger="app.rules.engine"):
        _choose(s, ["o260"])
    d = s.state.rules.decision
    assert d.resume["request"]["done"] == [] and d.resume["request"]["restarts"] == 1  # (not mendable: asked again, as before)
    failed = [r for r in caplog.records if r.name == "app.rules.engine" and r.levelno >= logging.ERROR]
    assert len(failed) == 1 and failed[0].exc_info is not None and "RuntimeError" in caplog.text


def test_a_trial_that_is_refused_is_not_logged(cards, monkeypatch, caplog):
    import logging

    s = build(cards)
    _asked(s, cards, monkeypatch, site=_refuses_o0)
    _choose(s, [f"o{i}" for i in range(MAX_OPTION_IDS)])
    with caplog.at_level(logging.DEBUG, logger="app.rules.engine"):
        _choose(s, ["o260"])  # (the trial, none, is refused too: an answer, not a failure)
    assert s.state.rules.decision.resume["request"]["restarts"] == 1
    assert not [r for r in caplog.records if r.name == "app.rules.engine" and r.levelno >= logging.WARNING]


# -- gaps J (review 7 m1) -- "automatic" is judged on who answers (the client), not on the seat answered for: a person making the target dummy's
# choices (723.5, the decision's decider) is never held to the restart cap, and the test opponent making a person's choices always is ---------
def _restarts_as(s, client, answers):
    """``client`` answers page 1 (o0 … o249, which no last page mends) then each last page of ``answers``; the restarts after each."""
    seen = []
    for last in answers:
        if not s.state.rules.decision.resume["request"]["done"]:  # (a plain refusal keeps the pages taken: only the last page is asked)
            _choose_as(s, client, [f"o{i}" for i in range(MAX_OPTION_IDS)])
        try:
            _choose_as(s, client, [last])
        except ActionError:
            seen.append("refused")
            continue
        seen.append(s.state.rules.decision.resume["request"]["restarts"])
    return seen


def _choose_as(s, client, ids):
    d = s.state.rules.decision
    assert d is not None and d.player != client and d.decider == client
    payload = {"type": "choose", "decision_id": d.id, "option_ids": ids}
    if autoseat.is_bot(s.state, client):
        s.perform_bot(client, payload)  # (as bot.step sends it)
    else:
        act(s, client, **payload)


@pytest.mark.parametrize(("seat", "asked", "client", "expected"), [
    ("dummy", "p2", "p1", [1, 2, 3, 4]),  # (Alice answers for the dummy: a person, as many restarts as she has new answers)
    ("bot", "p1", "p2", [1, 2, "refused", "refused"]),  # (the test opponent answers for Alice: the server, capped)
])
def test_the_restart_cap_follows_who_answers_not_whose_question(cards, monkeypatch, seat, asked, client, expected):
    s = _seated(cards, seat)
    _asked_of(s, cards, monkeypatch, asked, least=0, decider=client)  # (as Opposition Agent asks a search: 723.5, decider_of)
    assert _restarts_as(s, client, ["o260", "o261", "o262", "o263"]) == expected
    check(s)
    s = reloaded(s)
    d = s.state.rules.decision
    assert d is not None and d.player == asked and d.decider == client
    check(s)
