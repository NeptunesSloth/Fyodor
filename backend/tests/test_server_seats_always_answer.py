"""-- gaps E -- a seat the server plays for (the test opponent, app/game/bot.py; the target dummy, app/game/dummy.py) never leaves the
table waiting while an answer the engine accepts exists.

* 509.1c: Gaea's Protector ("Gaea's Protector must be blocked if able.", real Oracle text) attacks a player whose only creature is a
  Grizzly Bears that can block it. Blocking with nothing is refused, so the test opponent (each level) and the target dummy (each blocks
  setting) block it with the Bears: the turn clock's ``required_blocks`` (app/game/clock_defaults.py), one function for all three.
* Every decision kind the engine asks (``rules_state.DecisionKind``): the test opponent and the dummy answer it (a no-op step stands for
  the engine's own continuation), so ``bot.step`` / the session's dummy loop never return without an answer.
Each scenario checks replay and a save and a load.
"""

from __future__ import annotations

import typing

import pytest

from app.cards.images import ImageStore
from app.cards.importer import build_database
from app.cards.repository import CardRepository
from app.game import bot
from app.game.factory import PlayerSetup, new_game
from app.game.rules_state import Decision, DecisionKind, DecisionOption
from app.game.session import GameSession
from app.game.state import GameSettings
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act, deck, engine_pays, turn_on
from tests.wave9c_kit import check

PROTECTOR = card("Gaea's Protector", set_code="gae", number="1", mana_cost="{3}{G}", cmc=4.0, type_line="Creature — Elemental Warrior",
                 oracle_text="Gaea's Protector must be blocked if able.", colors=["G"], color_identity=["G"], power="2", toughness="5")


@pytest.fixture()
def cards(settings):
    settings.ensure_dirs()
    build_database([*fixture_cards(), PROTECTOR], settings.cards_db_path, meta={"bulk_type": "test"})
    repo = CardRepository(settings.cards_db_path, ImageStore(settings.images_dir))
    yield repo
    repo.close()


def _by(s: GameSession, name: str, pid: str) -> str:
    return next(c.id for c in s.state.cards.values() if c.name == name and c.owner == pid and c.zone == f"{pid}:library")


def _drive(s: GameSession, until) -> None:
    """Alice passes; the test opponent plays (``bot.step``); the dummy answers by itself."""
    for _ in range(80):
        if until(s):
            return
        if bot.pending(s.state) is not None:
            assert bot.step(s) is not None, "the test opponent gave no answer"
            continue
        d = s.state.rules.decision
        assert d is None or d.player == "p1", f"the table waits for {d.player}: {d.kind} {d.prompt}"
        if d is not None and d.kind == "declare_attackers":
            return
        act(s, "p1", type="pass_priority")
    raise AssertionError("stuck")


def _protector_attacks(s: GameSession) -> tuple[str, str]:
    """Alice's Gaea's Protector, grown to 12/15 (a block only loses the Bears), attacks p2, who has a Grizzly Bears."""
    protector, bears = _by(s, "Gaea's Protector", "p1"), _by(s, "Grizzly Bears", "p2")
    act(s, "p1", type="move", card_ids=[protector], to={"zone": "battlefield", "player": "p1"})
    act(s, "p1", type="move", card_ids=[bears], to={"zone": "battlefield", "player": "p2"})
    act(s, "p1", type="set_counter", card_id=protector, kind="+1/+1", value=10)
    turn_on(s, "full")
    engine_pays(s.state)
    _drive(s, lambda s: (d := s.state.rules.decision) is not None and d.kind == "declare_attackers" and d.player == "p1")
    act(s, "p1", type="declare_attackers", attackers=[{"card_id": protector, "target": "p2"}])
    _drive(s, lambda s: s.state.turn.phase in ("combat_damage", "end_combat", "main2"))
    return protector, bears


def _two_seats(cards, level: str | None = None) -> GameSession:
    alice = deck(cards, "Krenko, Mob Boss", [(1, "Gaea's Protector"), (20, "Forest")])
    bob = deck(cards, "Krenko, Mob Boss", [(1, "Grizzly Bears"), (20, "Forest")])
    state = new_game([PlayerSetup("Alice", cards=alice), PlayerSetup("Opponent", cards=bob)], name="Deck test", format="sandbox",
                     settings=GameSettings(starting_life=40, allow_test_objects=True), shuffle=False, first_player=0)
    if level is not None:  # (the opponent the server plays for: set as the table is made, as the bot seat handler does)
        state.players["p2"].bot = "simple"
        state.players["p2"].bot_level = level  # type: ignore[assignment]
    return GameSession(state, cards=cards)


@pytest.mark.parametrize("level", ["simple", "intermediate", "advanced"])
def test_the_test_opponent_blocks_an_attacker_that_must_be_blocked(cards, level):
    s = _two_seats(cards, level)
    protector, bears = _protector_attacks(s)
    assert s.state.cards[bears].zone == "p2:graveyard" and s.state.players["p2"].life == 40  # (it blocked, 509.1c)
    check(s)


@pytest.mark.parametrize("blocks", ["never", "chump", "all"])
def test_the_target_dummy_blocks_an_attacker_that_must_be_blocked(cards, blocks):
    alice = deck(cards, "Krenko, Mob Boss", [(1, "Gaea's Protector"), (20, "Forest")])
    state = new_game([PlayerSetup("Alice", cards=alice)], name="Deck test", format="sandbox",
                     settings=GameSettings(starting_life=40, allow_test_objects=True), shuffle=False, first_player=0)
    s = GameSession(state, cards=cards)
    act(s, "p1", type="add_dummy")
    act(s, "p1", type="spawn_card", card_id=cards.resolve("Grizzly Bears")["id"], player="p2")
    bears = next(c.id for c in s.state.cards.values() if c.name == "Grizzly Bears" and c.owner == "p2")
    if blocks != "never":
        act(s, "p1", type="set_dummy", blocks=blocks)
    protector = _by(s, "Gaea's Protector", "p1")
    act(s, "p1", type="move", card_ids=[protector], to={"zone": "battlefield", "player": "p1"})
    act(s, "p1", type="set_counter", card_id=protector, kind="+1/+1", value=10)
    turn_on(s, "full")
    engine_pays(s.state)
    _drive(s, lambda s: (d := s.state.rules.decision) is not None and d.kind == "declare_attackers" and d.player == "p1")
    act(s, "p1", type="declare_attackers", attackers=[{"card_id": protector, "target": "p2"}])
    assert any(a.actor == "p2" and a.type == "declare_blockers" and a.blocks for a in s.history.actions)
    _drive(s, lambda s: s.state.turn.phase in ("end_combat", "main2"))
    assert s.state.cards[bears].zone == "p2:graveyard" and s.state.players["p2"].life == 40
    check(s)


# -- every decision kind -------------------------------------------------------------------------------------------------------------
def _noop(plan, d, chosen):  # (the engine's own continuation of the question: nothing more here)
    return None


def _question(kind: str, player: str) -> Decision:
    options = [DecisionOption(id=f"o{i}", label=f"Option {i}") for i in range(3)]
    extra: dict[str, typing.Any] = {}
    if kind == "confirm":
        options = [DecisionOption(id="yes", label="Yes"), DecisionOption(id="no", label="No")]
    if kind == "order":
        extra = {"min_choices": 3, "max_choices": 3}
    if kind == "choose_cards":
        extra = {"min_choices": 2, "max_choices": 2}
    if kind == "reconcile":
        options = [DecisionOption(id=f"q{q}:{a}", label=a, group=f"Question {q}") for q in range(2) for a in ("here", "there")]
        extra = {"min_choices": 2, "max_choices": 2}
    resume: dict[str, typing.Any] = {"step": "gaps_e_noop"}
    if kind == "divide":
        extra = {"min_choices": 3, "max_choices": 3}
        resume = {**resume, "total": 7, "least": 1}
    return Decision(id=f"gapsE{kind}", player=player, kind=kind, prompt=f"A {kind} question", options=options, resume=resume, **extra)


KINDS = [k for k in typing.get_args(DecisionKind) if k not in ("declare_attackers", "declare_blockers")]  # (combat: the scenarios above)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("seat", ["opponent", "dummy"])
def test_every_decision_kind_gets_an_answer(cards, monkeypatch, kind, seat):
    from app.rules import engine

    monkeypatch.setitem(engine.RESUME, "gaps_e_noop", _noop)
    if seat == "opponent":
        s = _two_seats(cards, "simple")
    else:
        alice = deck(cards, "Krenko, Mob Boss", [(20, "Forest")])
        s = GameSession(new_game([PlayerSetup("Alice", cards=alice)], name="Deck test", format="sandbox",
                                 settings=GameSettings(starting_life=40, allow_test_objects=True), shuffle=False, first_player=0), cards=cards)
        act(s, "p1", type="add_dummy")
    turn_on(s, "full")
    s.state.rules.decision = _question(kind, "p2")
    s.state.rules.priority = None
    if seat == "opponent":
        assert bot.pending(s.state) == "p2"
        assert bot.step(s) is not None, f"no answer to {kind}"
    else:
        s._answer_for_dummy()
    d = s.state.rules.decision
    assert d is None or d.id != f"gapsE{kind}", f"{seat} left {kind} unanswered"


def test_a_failing_dummy_fallback_never_breaks_the_test_opponent(cards, monkeypatch, caplog):
    """-- gaps F (review M4) -- the dummy's answers are the bot's last fallback: if working them out fails, the bot's own answers and the
    clock's remain, and the failure is logged (as dummy.with_clock does for the clock's)."""
    from app.game import dummy
    from app.rules import engine

    own = dummy.answers

    def broken(d, *, state=None, **kw):  # (the bot's last fallback reads the table: that call fails; its policy's own use of them stays)
        if state is not None:
            raise RuntimeError("no dummy answers")
        return own(d, **kw)

    monkeypatch.setitem(engine.RESUME, "gaps_e_noop", _noop)
    monkeypatch.setattr(dummy, "answers", broken)
    s = _two_seats(cards, "simple")
    turn_on(s, "full")
    s.state.rules.decision = _question("choose_cards", "p2")
    s.state.rules.priority = None
    assert bot.step(s) is not None
    assert s.state.rules.decision is None or s.state.rules.decision.id != "gapsEchoose_cards"
    assert "dummy" in caplog.text
