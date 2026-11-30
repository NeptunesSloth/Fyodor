"""-- gaps G1 -- turning automation on with more questions than one answer can name (``Choose.option_ids``: at most MAX_OPTION_IDS).

Reconciliation asks one question per creature of the active player whose summoning sickness the table can't show ("Did it come under
your control this turn?", 302.6) and one about the land for the turn. With 300 creatures that was 301 picks in one answer, which decide()
refuses: the configure action itself was refused and automation could not be turned on. The questions are now asked MAX_OPTION_IDS at
a time (app/rules/reconcile.py ``_ask``), each page's answers taken in as it is answered; the open questions stay listed. Answered as a
player would, by the target dummy and the test opponent; the turn clock leaves it to the table (only the table knows: clock_defaults
TABLE_ONLY). Every scenario checks replay and a save/load round trip, also between pages.
"""

from __future__ import annotations

from app.game import bot, clock_defaults, dummy
from app.game.actions import MAX_OPTION_IDS
from tests.game_helpers import act
from tests.test_rules_combat import table
from tests.wave9c_kit import check, reloaded

CREATURES = 300


def turned_on(cards):
    """A sandbox table: 300 creature tokens of Alice's made by hand in her main phase, then automation turned on."""
    s = table(cards)
    act(s, "p1", type="phase", to="main1")
    for _ in range(2):
        act(s, "p1", type="create_token", player="p1", count=CREATURES // 2,
            token={"name": "Soldier", "type_line": "Token Creature — Soldier", "power": "1", "toughness": "1"})
    act(s, "p1", type="configure", automation="full")
    return s


def soldiers(s):
    return [cid for cid in s.state.zones["p1:battlefield"] if s.state.cards[cid].name == "Soldier"]


def _first_answers(d, value):
    """One answer per question: ``value`` for each creature ("old" / "new" / "manual"), "Not yet" for the land."""
    return [o.id for o in d.options if o.id.endswith(f":{value}") or o.id == "land:no"]


def test_300_creatures_are_asked_about_a_page_at_a_time(cards):
    s = turned_on(cards)
    army = soldiers(s)
    assert len(army) == CREATURES
    d = s.state.rules.decision
    assert d.kind == "reconcile" and d.player == "p1" and d.min_choices == d.max_choices == MAX_OPTION_IDS
    assert len({o.group for o in d.options}) == MAX_OPTION_IDS and "301 answers" in d.prompt and "the rest next" in d.prompt
    assert len(s.view("p2")["rules"]["reconcile"]) == CREATURES + 1  # (the list is public, the answers aren't)
    act(s, "p1", type="choose", decision_id=d.id, option_ids=_first_answers(d, "new"))
    r = s.state.rules
    d = r.decision
    assert d.kind == "reconcile" and d.min_choices == d.max_choices == CREATURES + 1 - MAX_OPTION_IDS
    assert len(r.reconcile) == CREATURES + 1 - MAX_OPTION_IDS
    assert sum(r.controlled_since[c].turn == s.state.turn.number for c in army) == MAX_OPTION_IDS  # (the first page's answers, taken in)
    check(s)  # (a save between the pages)
    s = reloaded(s)
    act(s, "p1", type="choose", decision_id=d.id, option_ids=_first_answers(d, "old"))
    r = s.state.rules
    assert r.decision is None and r.reconcile == [] and r.priority == "p1"
    assert sum(r.controlled_since[c].turn == s.state.turn.number for c in army) == MAX_OPTION_IDS
    assert sum(r.controlled_since[c].turn == 0 for c in army) == CREATURES - MAX_OPTION_IDS
    check(s)


def _answered_by(s, tries) -> int:
    pages = 0
    while (d := s.state.rules.decision) is not None and d.kind == "reconcile":
        pages += 1
        assert pages <= 3, "the pages never end"
        for payload in tries(s, d):
            try:
                act(s, "p1", **payload)
                break
            except Exception:  # noqa: BLE001 - an answer refused: the next
                continue
        else:
            raise AssertionError("no answer accepted")
    return pages


def test_the_dummy_and_the_test_opponent_answer_every_page(cards):
    for tries in (lambda s, d: dummy.answers(d, state=s.state, info=s.cards),
                  lambda s, d: bot.decide(bot.observe(s.state, "p1", s.cards), s.cards, {})):
        s = turned_on(cards)
        assert _answered_by(s, tries) == 2
        assert s.state.rules.reconcile == [] and all(c in s.state.rules.controlled_since or s.state.rules.card_mode(c) == "manual"
                                                     for c in soldiers(s))
        check(s)


def test_the_turn_clock_leaves_every_page_to_the_table(cards):
    s = turned_on(cards)
    assert clock_defaults.answers(s.state, "p1", s.cards) == []
    d = s.state.rules.decision
    act(s, "p1", type="choose", decision_id=d.id, option_ids=_first_answers(d, "old"))
    assert s.state.rules.decision.kind == "reconcile" and clock_defaults.answers(s.state, "p1", s.cards) == []
    check(s)


# -- gaps H (review 5, pre-existing) -- the turn player leaves between the pages: the questions still open were about them and their
# creatures (their summoning sickness, their land for the turn), so none is left behind half-asked; the game goes on with the others -----------
def test_the_turn_player_leaving_between_the_pages_leaves_no_question_open(cards):
    s = table(cards, players=3)
    act(s, "p1", type="phase", to="main1")
    for _ in range(2):
        act(s, "p1", type="create_token", player="p1", count=CREATURES // 2,
            token={"name": "Soldier", "type_line": "Token Creature — Soldier", "power": "1", "toughness": "1"})
    act(s, "p1", type="configure", automation="full")
    d = s.state.rules.decision
    act(s, "p1", type="choose", decision_id=d.id, option_ids=_first_answers(d, "new"))
    assert s.state.rules.decision.kind == "reconcile" and s.state.rules.reconcile
    act(s, "p1", type="concede")
    r = s.state.rules
    assert r.reconcile == [] and s.view("p2")["rules"]["reconcile"] == []
    assert r.decision is None or r.decision.kind != "reconcile"
    assert r.winner is None and (r.decision is not None or r.priority in ("p2", "p3"))  # (the turn goes on without them, 800.4j)
    check(s)
    s = reloaded(s)
    assert s.state.rules.reconcile == []
    check(s)


def test_a_question_about_someone_still_playing_is_asked_of_who_answers_for_the_turn(cards):
    """(no question of reconciliation is about anyone but the turn player today: one about Bob, put in by hand, stands for any that would be)"""
    from app.game.rules_state import ReconcileItem

    s = table(cards, players=3)
    act(s, "p1", type="phase", to="main1")
    for _ in range(2):
        act(s, "p1", type="create_token", player="p1", count=CREATURES // 2,
            token={"name": "Soldier", "type_line": "Token Creature — Soldier", "power": "1", "toughness": "1"})
    act(s, "p1", type="configure", automation="full")
    d = s.state.rules.decision
    act(s, "p1", type="choose", decision_id=d.id, option_ids=_first_answers(d, "new"))
    s.state.rules.reconcile.append(ReconcileItem(id="land", player="p2", question="Has Bob played a land this turn?"))
    act(s, "p1", type="concede")
    r = s.state.rules
    assert [item.player for item in r.reconcile] == ["p2"]
    d = r.decision
    assert d is not None and d.kind == "reconcile" and d.player == "p2" and {o.id for o in d.options} == {"land:yes", "land:no"}
    act(s, "p2", type="choose", decision_id=d.id, option_ids=["land:no"])
    assert s.state.rules.reconcile == [] and (s.state.rules.decision is None or s.state.rules.decision.kind != "reconcile")
    check(s)


# -- gaps J (review 7 m2) -- a player who isn't the turn player leaves while the page is open: their questions go (``forget``) and so do they
# from the page already asked (asked again without them), so the turn player never answers about a card that left the game -----------------
def test_a_page_open_loses_the_questions_of_a_player_who_leaves(cards):
    s = table(cards, players=3)
    act(s, "p1", type="phase", to="main1")
    act(s, "p1", type="create_token", player="p1", count=2,
        token={"name": "Soldier", "type_line": "Token Creature — Soldier", "power": "1", "toughness": "1"})
    act(s, "p2", type="create_token", player="p2", token={"name": "Ox", "type_line": "Token Creature — Ox", "power": "2", "toughness": "2"})
    ox = next(cid for cid, c in s.state.cards.items() if c.name == "Ox")
    act(s, "p1", type="move", card_ids=[ox], to={"zone": "battlefield", "player": "p1"})  # (Alice took Bob's Ox by hand)
    assert s.state.cards[ox].controller == "p1" and s.state.cards[ox].owner == "p2"
    act(s, "p1", type="configure", automation="full")
    d = s.state.rules.decision
    assert d.kind == "reconcile" and f"sick:{ox}" in {o.group for o in d.options}
    act(s, "p2", type="concede")
    r = s.state.rules
    d = r.decision
    assert d is not None and d.kind == "reconcile" and d.player == "p1"
    assert f"sick:{ox}" not in {item.id for item in r.reconcile}
    assert {o.group for o in d.options} == {item.id for item in r.reconcile} and d.min_choices == d.max_choices == len(r.reconcile) == 3
    check(s)
    s = reloaded(s)
    d = s.state.rules.decision
    act(s, "p1", type="choose", decision_id=d.id, option_ids=_first_answers(d, "new"))
    r = s.state.rules
    assert r.reconcile == [] and ox not in r.controlled_since and len(soldiers(s)) == 2
    assert all(r.controlled_since[c].turn == s.state.turn.number for c in soldiers(s))
    check(s)


# -- gaps J (review 7 m3) -- a question about a player who left the game earlier goes as anyone leaves (never asked of who answers for the turn
# now: their facts are moot, 800.4a), and a finished game keeps no question open --------------------------------------------------------------
def _four(cards):
    from app.game.factory import DeckCard, PlayerSetup, new_game
    from app.game.session import GameSession

    def deck():
        cmd = cards.resolve("Krenko, Mob Boss")
        return [DeckCard("commander", 1, cmd["name"], cmd["id"]), DeckCard("main", 10, "Forest", cards.resolve("Forest")["id"])]

    return GameSession(new_game([PlayerSetup(n, cards=deck()) for n in ("Alice", "Bob", "Carol", "Dan")], shuffle=False), cards=cards)


def test_a_question_about_a_player_who_left_earlier_is_never_asked(cards):
    """(no such question is made today: one about Bob, put in by hand after he left, stands for any that would be)"""
    from app.game.rules_state import ReconcileItem

    s = _four(cards)
    act(s, "p1", type="phase", to="main1")
    act(s, "p1", type="create_token", player="p1", token={"name": "Soldier", "type_line": "Token Creature — Soldier", "power": "1",
                                                          "toughness": "1"})
    act(s, "p1", type="configure", automation="full")
    assert s.state.rules.decision.kind == "reconcile"
    act(s, "p2", type="concede")
    s.state.rules.reconcile.append(ReconcileItem(id="land", player="p2", question="Has Bob played a land this turn?"))
    act(s, "p1", type="concede")  # (Carol answers for the turn now, 800.4h-j: nothing about Bob is hers to answer)
    r = s.state.rules
    assert r.reconcile == [] and (r.decision is None or r.decision.kind != "reconcile") and r.winner is None
    check(s)
    s = reloaded(s)
    assert s.state.rules.reconcile == []
    check(s)


def test_the_game_over_keeps_no_question_open(cards):
    s = table(cards)
    act(s, "p1", type="phase", to="main1")
    act(s, "p1", type="create_token", player="p1", token={"name": "Soldier", "type_line": "Token Creature — Soldier", "power": "1",
                                                          "toughness": "1"})
    act(s, "p1", type="configure", automation="full")
    assert s.state.rules.decision.kind == "reconcile" and len(s.state.rules.reconcile) == 2
    act(s, "p2", type="concede")
    r = s.state.rules
    assert r.winner == "p1" and r.decision is None and r.reconcile == []
    assert s.view("p1")["rules"]["reconcile"] == [] and s.view("p2")["rules"]["reconcile"] == []
    check(s)
    s = reloaded(s)
    assert s.state.rules.reconcile == [] and s.state.rules.winner == "p1"
    check(s)
