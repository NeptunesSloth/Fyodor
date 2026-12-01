"""Choosing more cards than one answer can name, asked a page at a time (app/rules/answer_pages.py ``pick``).

Nefarious Lich: "If damage would be dealt to you, exile that many cards from your graveyard instead." Blaze for 300 at yourself with 310
cards in your graveyard: exile 300 of them, your choice (614.1a, 614.6). An answer names at most 250 options (``Choose.option_ids``), so
"choose 300" was refused (the decide() backstop). It is now asked as 250 and then the last 50, among the cards not chosen yet; the cards
are exiled together once all 300 are chosen, as one answer would have exiled them. Every scenario checks the replay and a save/load
round trip, and that the turn clock can answer.
"""

from __future__ import annotations

import pytest

from app.cards.importer import build_database
from app.game import clock_defaults
from app.game.actions import MAX_OPTION_IDS
from app.game.history import History
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.test_rules_wave9b_exile_permission import reloaded
from tests.wave9c_kit import build, check, life, mana, put, to_hand
from tests.wave110b_kit import EXTRA as W110B

BLAZE = card("Blaze", set_code="tst", number="BZ1", mana_cost="{X}{R}", cmc=1.0, type_line="Sorcery",
             oracle_text="Blaze deals X damage to any target.", colors=["R"], color_identity=["R"], keywords=[])
YARD, DAMAGE = 310, 300


@pytest.fixture()
def card_db(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), *W110B, BLAZE], settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def lich_takes_300(cards):
    s = build(cards, ["Nefarious Lich", "Blaze"], forests=YARD + 20)
    put(s, "Nefarious Lich")
    while len(s.state.zones.get("p1:graveyard", [])) < YARD:
        lib = [c for c in s.state.zones["p1:library"] if s.state.cards[c].name == "Forest"]
        act(s, "p1", type="move", card_ids=lib[: min(MAX_OPTION_IDS, YARD - len(s.state.zones.get("p1:graveyard", [])))],
            to={"zone": "graveyard"})
    mana(s, R=1)
    for _ in range(DAMAGE // 100):  # (a mana intent adds at most 100 of a kind)
        mana(s, C=100)
    act(s, "p1", type="cast_spell", card_id=to_hand(s, "Blaze").id, targets=["p1"], x_value=DAMAGE)
    for _ in range(6):
        d = s.state.rules.decision
        if d is not None and d.kind == "choose_cards":
            return s
        assert d is None, d
        act(s, s.state.rules.priority, type="pass_priority")
    raise AssertionError("no exile question")


def test_300_of_310_graveyard_cards_are_chosen_in_two_pages(cards):
    s = lich_takes_300(cards)
    yard = list(s.state.zones["p1:graveyard"])
    d = s.state.rules.decision
    assert d.player == "p1" and d.min_choices == d.max_choices == MAX_OPTION_IDS and len(d.options) == YARD
    first = yard[10:10 + MAX_OPTION_IDS]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=first)
    d = s.state.rules.decision
    assert d.min_choices == d.max_choices == DAMAGE - MAX_OPTION_IDS
    assert "the rest next" not in d.prompt  # (the last page)
    assert {o.id for o in d.options} == set(yard) - set(first)  # (among the cards not chosen yet)
    assert all(c in s.state.zones["p1:graveyard"] for c in yard)  # (nothing is exiled until every card is chosen)
    check(s)  # (a save between the pages)
    s = reloaded(s)
    second = [c for c in yard if c not in first][: DAMAGE - MAX_OPTION_IDS]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=second)
    for _ in range(6):
        if not s.state.zones.get("stack"):
            break
        act(s, s.state.rules.priority, type="pass_priority")
    left = {c for c in s.state.zones["p1:graveyard"] if s.state.cards[c].name != "Blaze"}  # (Blaze itself, resolved)
    assert left == set(yard) - set(first) - set(second)
    assert all(s.state.cards[c].zone == "p1:exile" for c in first + second)
    assert life(s) == 40 and "p1" not in s.state.rules.lost
    check(s)
    assert History.from_dict(s.history.to_dict()).rebuild().model_dump(mode="json") == s.state.model_dump(mode="json")


def test_the_turn_clock_answers_every_page(cards):
    s = lich_takes_300(cards)
    for _ in range(4):
        d = s.state.rules.decision
        if d is None or d.kind != "choose_cards":
            break
        answers = clock_defaults.answers(s.state, "p1", s.cards)
        assert answers and all(len(a["option_ids"]) <= MAX_OPTION_IDS for a in answers)
        act(s, "p1", **answers[0])
    assert s.state.rules.decision is None or s.state.rules.decision.kind != "choose_cards"
    assert len([c for c in s.state.cards.values() if c.zone == "p1:exile"]) == DAMAGE
    check(s)


def test_the_whole_answer_is_checked_as_one_answer_is(cards, monkeypatch):
    """The one whole-answer check engine.choose makes besides the count (effects.check_total_power: "total power 4 or less", a party, distinct
    names) runs on each page and, once every page is answered, on the whole answer, as it would on one answer."""
    from app.rules import effects

    seen = []
    real = effects.check_total_power
    monkeypatch.setattr(effects, "check_total_power", lambda plan, d, chosen: (seen.append((d.min_choices, len(chosen))), real(plan, d, chosen)))
    s = lich_takes_300(cards)
    for _ in range(2):
        d = s.state.rules.decision
        act(s, "p1", type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][: d.min_choices])
    assert (DAMAGE, DAMAGE) in seen  # (the whole answer: 300 chosen of a question of 300)


@pytest.mark.parametrize("mode", ["pick", "order"])
def test_a_long_prompt_keeps_its_page_text_and_whole_card_names(cards, mode):
    """A page's own words ("choose 250 now, the rest next", "(250 of 300 so far)") are never cut off a long prompt, and a card named
    in it (a ‹granter#…› reference, shown as the card's name) is never cut in half."""
    from app.game.rules_state import DecisionOption
    from app.rules import answer_pages
    from app.rules.plan import Plan
    from tests.test_rules_wave9b_exile_permission import build as table

    s = table(cards)
    plan = Plan(s.state, "p1", s.cards, None)
    forest = next(c for c in s.state.cards.values() if c.name == "Forest")
    prompt = "x" * 290 + f" ‹granter#{forest.id}.1› and more words after it"
    options = [DecisionOption(id=f"o{i}", label=f"Card {i}") for i in range(300)]
    if mode == "pick":
        answer_pages.pick(plan, player="p1", prompt=prompt, options=options, n=300, resume={"step": "put_back"})
        words = ": choose 250 now, the rest next"
    else:
        answer_pages.order(plan, player="p1", prompt=prompt, options=options, resume={"step": "order_library"})
        words = ": choose the next 250 in the order, you order them next"
    d = plan.rules.decision
    assert words in d.prompt and "‹" not in d.prompt and "granter" not in d.prompt
    request = d.resume["request"]
    request["done"] = [f"o{i}" for i in range(250)]
    answer_pages._ask(plan, request, None)
    d = plan.rules.decision
    assert "(250 of 300 so far)" in d.prompt and "‹" not in d.prompt and len(d.prompt) <= 300


# -- gaps G1 (review 4 I2, M1) -- a whole answer refused once the last page is in: asked again from the first page only when no answer to the
# last page could be accepted; a refused whole answer given again after that is refused plainly (the dummy, the clock and the test opponent
# never loop) ---------------------------------------------------------------------------------------------------------------------------
def _exile_refuses(s, monkeypatch, rule):
    """The real step the pages stand for (Nefarious Lich's exile), refusing the whole answers ``rule`` names (replay applies the recorded
    steps, so the refusal is only met while the answer is compiled)."""
    from app.game.errors import ActionError
    from app.rules import engine

    step = s.state.rules.decision.resume["request"]["final"]["step"]
    real = engine.RESUME[step]

    def refusing(plan, d, chosen):
        if rule(chosen):
            raise ActionError("Those cards can't be exiled together")
        return real(plan, d, chosen)

    monkeypatch.setitem(engine.RESUME, step, refusing)


def _page_ids(s):
    return [o.id for o in s.state.rules.decision.options]


def test_a_pick_page_another_answer_mends_is_refused_plainly(cards, monkeypatch):
    from app.game.errors import ActionError

    s = lich_takes_300(cards)
    yard = _page_ids(s)
    _exile_refuses(s, monkeypatch, lambda chosen: yard[MAX_OPTION_IDS] in chosen)
    act(s, "p1", type="choose", decision_id=s.state.rules.decision.id, option_ids=yard[:MAX_OPTION_IDS])
    page = s.state.rules.decision
    with pytest.raises(ActionError, match="exiled together"):  # (the last 50 of the 60 left would be accepted)
        act(s, "p1", type="choose", decision_id=page.id, option_ids=yard[MAX_OPTION_IDS:DAMAGE])
    assert s.state.rules.decision.id == page.id and s.state.rules.decision.resume["request"]["done"] == yard[:MAX_OPTION_IDS]
    check(s)
    s = reloaded(s)
    act(s, "p1", type="choose", decision_id=page.id, option_ids=yard[YARD - (DAMAGE - MAX_OPTION_IDS):])
    assert sum(s.state.cards[c].zone == "p1:exile" for c in yard) == DAMAGE
    check(s)


def test_a_pick_page_no_answer_mends_asks_again_then_the_same_answer_is_refused_plainly(cards, monkeypatch):
    from app.game.errors import ActionError

    s = lich_takes_300(cards)
    yard = _page_ids(s)
    _exile_refuses(s, monkeypatch, lambda chosen: yard[0] in chosen)
    act(s, "p1", type="choose", decision_id=s.state.rules.decision.id, option_ids=yard[:MAX_OPTION_IDS])
    act(s, "p1", type="choose", decision_id=s.state.rules.decision.id, option_ids=yard[MAX_OPTION_IDS:DAMAGE])
    d = s.state.rules.decision
    assert d.resume["request"]["done"] == [] and "again" in d.prompt and d.resume["request"]["restarts"] == 1
    check(s)
    s = reloaded(s)
    act(s, "p1", type="choose", decision_id=d.id, option_ids=yard[:MAX_OPTION_IDS])
    page = s.state.rules.decision
    with pytest.raises(ActionError, match="exiled together"):  # (the same whole answer again: refused, not asked again once more)
        act(s, "p1", type="choose", decision_id=page.id, option_ids=yard[MAX_OPTION_IDS:DAMAGE])
    assert s.state.rules.decision.id == page.id
    act(s, "p1", type="choose", decision_id=page.id, option_ids=yard[MAX_OPTION_IDS + 1:DAMAGE + 1])  # (another whole answer: asked again)
    assert s.state.rules.decision.resume["request"]["done"] == [] and s.state.rules.decision.resume["request"]["restarts"] == 2
    check(s)


@pytest.mark.parametrize("who", ["dummy", "clock", "bot"])
def test_the_server_seats_never_loop_on_a_whole_answer_no_last_page_mends(cards, monkeypatch, who):
    """(review 4 M1) a question of 300 picks: the seat's first page always holds the card the whole answer may not have. It is asked again
    once; the same whole answer again is refused plainly, and the seat stops (the table decides), never an endless loop."""
    from app.game import bot, dummy
    from app.game.errors import ActionError

    s = lich_takes_300(cards)
    yard = _page_ids(s)
    _exile_refuses(s, monkeypatch, lambda chosen: yard[0] in chosen)
    accepted = 0
    for _ in range(12):
        d = s.state.rules.decision
        if d is None or d.kind != "choose_cards":
            break
        tries = {"dummy": lambda d=d: dummy.answers(d, state=s.state, info=s.cards),
                 "clock": lambda: clock_defaults.answers(s.state, "p1", s.cards),
                 "bot": lambda: bot.decide(bot.observe(s.state, "p1", s.cards), s.cards, {})}[who]()
        for payload in tries:
            try:
                act(s, "p1", **payload)
                accepted += 1
                break
            except ActionError:
                continue
        else:
            break  # (nothing accepted: the seat stops, the table decides)
    assert accepted <= 4, "the seat kept answering a question asked again and again"
    check(s)
