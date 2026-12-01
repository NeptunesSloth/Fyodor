"""Playtest of a Rakdos (Kuja) deck's loops: REPEAT, Yawgmoth's Will, escape targets, and hints, on real Oracle text.

Each test plays the loop by hand first, then checks REPEAT does exactly what playing it by hand does; replay and a save/load round trip
(wave9c_kit.check) after each.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cards.importer import build_database
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, card_named, check, mana

BIRGI = "Birgi, God of Storytelling // Harnfel, Horn of Bounty"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture()
def card_db(settings):
    base = {c["name"]: c for c in fixture_cards()}
    birgi = next(c for c in json.loads((FIXTURES / "brainstealer_dragon_cards.json").read_text(encoding="utf-8")) if c["name"] == BIRGI)
    extra = [birgi, *json.loads((FIXTURES / "rakdos_loops_cards.json").read_text(encoding="utf-8"))]
    for i, c in enumerate(extra):
        base[c["name"]] = card(c["name"], set_code="rkl", number=str(i), **{k: v for k, v in c.items() if k != "name"})
    settings.ensure_dirs()
    build_database(base.values(), settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def pool(s, pid="p1"):
    p = s.state.players[pid]
    return sum(p.mana.values()) + len(p.mana_units)


def stack(s):
    return [s.state.cards[cid].name for cid in s.state.zones.get("stack", [])]


def put(s, *names):
    for name in names:
        c = card_named(s, name)
        act(s, "p1", type="move", card_ids=[c.id], to={"zone": "battlefield", "player": "p1"})


def to_hand(s, *names):
    for name in names:
        c = card_named(s, name)
        act(s, "p1", type="move", card_ids=[c.id], to={"zone": "hand", "player": "p1"})


def last_log(s):
    return json.dumps(s.view("p1")["log"][-1], ensure_ascii=False)


# -- finding 1: each repeated action behaves as it does played by hand (HOLD PRIORITY) ------------------------------------------------
def birgi_loop(cards):
    """Ruby Medallion, Birgi; Seething Song on the stack (held); Reiterate with buyback copying it, played by hand once:
    cast Reiterate, pass (Birgi's trigger and Reiterate resolve), pass (the copy resolves): +1 R a loop."""
    s = build(cards, ["Ruby Medallion", BIRGI, "Seething Song", "Reiterate"])
    put(s, "Ruby Medallion", BIRGI)
    to_hand(s, "Seething Song", "Reiterate")
    act(s, "p1", type="set_prefs", hold_priority=True)
    mana(s, R=7)
    song, reiterate = card_named(s, "Seething Song"), card_named(s, "Reiterate")
    act(s, "p1", type="cast_spell", card_id=song.id)
    for _ in range(5):
        if s.state.zones["stack"] == [song.id]:
            break
        act(s, "p1", type="pass_priority")
    assert s.state.zones["stack"] == [song.id]
    for _ in range(2):
        before = pool(s)
        act(s, "p1", type="cast_spell", card_id=reiterate.id, buyback=True, targets=[song.id])
        for _ in range(2):  # (HOLD PRIORITY: Birgi's trigger and Reiterate, then the copy, one pass each)
            act(s, "p1", type="pass_priority")
        assert pool(s) == before + 1 and s.state.cards[reiterate.id].zone == "p1:hand"
    return s, song


def test_repeat_with_hold_priority_plays_each_action_as_by_hand(cards):
    s, song = birgi_loop(cards)
    recent = s.state.rules.recent["p1"]
    assert [p["type"] for p in recent[-3:]] == ["cast_spell", "pass_priority", "pass_priority"]
    before = pool(s)
    act(s, "p1", type="repeat_sequence", count=3, times=5)
    assert "repeated the sequence ×5" in last_log(s) and "stopped" not in last_log(s)
    assert s.state.zones["stack"] == [song.id] and pool(s) == before + 5
    check(s)


# -- finding 2: the iteration that ends the game is kept -------------------------------------------------------------------------------
def by_hand_until(s, done, limit=20):
    """Pass (answering nothing: no question comes up in these loops) until ``done()``."""
    for _ in range(limit):
        if done():
            return
        assert s.state.rules.decision is None
        act(s, "p1", type="pass_priority")
    raise AssertionError("never got there")


def wizard_loop(cards):
    """Ruby Medallion, Reiterate with buyback copying a held Seething Song (mana-neutral), a Wizard token from Vivi's Persistence that
    deals 1 damage to each opponent whenever Alice casts a noncreature spell; the loop played once by hand. Returns (session, count)."""
    s = build(cards, ["Ruby Medallion", "Seething Song", "Reiterate", "Vivi's Persistence"])
    put(s, "Ruby Medallion")
    to_hand(s, "Seething Song", "Reiterate", "Vivi's Persistence")
    mana(s, B=4, R=7)
    act(s, "p1", type="cast_spell", card_id=card_named(s, "Vivi's Persistence").id)
    by_hand_until(s, lambda: not s.state.zones.get("stack"))
    act(s, "p1", type="set_prefs", hold_priority=True)
    song, reiterate = card_named(s, "Seething Song"), card_named(s, "Reiterate")
    act(s, "p1", type="cast_spell", card_id=song.id)
    by_hand_until(s, lambda: s.state.zones["stack"] == [song.id])
    act(s, "p1", type="cast_spell", card_id=reiterate.id, buyback=True, targets=[song.id])
    by_hand_until(s, lambda: s.state.zones["stack"] == [song.id])
    recent = s.state.rules.recent["p1"]
    count = len(recent) - max(i for i, p in enumerate(recent) if p["type"] == "cast_spell")
    return s, count


def test_repeat_keeps_the_iteration_that_wins_the_game(cards):
    """Ruby Medallion, Reiterate with buyback copying a held Seething Song (mana-neutral), and a Wizard token from Vivi's Persistence
    that deals 1 damage to each opponent whenever Alice casts a noncreature spell: one damage a loop. Bob at 3 life: the third
    repeated iteration wins the game (104.3a, 704.5a); it is applied, not rolled back, and the repeat stops there."""
    s, count = wizard_loop(cards)
    act(s, "p1", type="set_life", player="p2", value=3)
    act(s, "p1", type="repeat_sequence", count=count, times=10)
    assert s.state.rules.winner == "p1" and s.state.players["p2"].life == 0
    assert "repeated the sequence ×3" in last_log(s) and "The game is over" in last_log(s)
    check(s)


def test_the_winning_iteration_is_kept_even_if_it_did_something_random(cards, monkeypatch):
    """A game won is final (104.2a): the iteration that won is kept even if it also did something random (a shuffle, a roll), which
    would otherwise undo an iteration ("it isn't deterministic"). Simulated: every mana step counts as random here."""
    from app.rules import engine

    s, count = wizard_loop(cards)
    act(s, "p1", type="set_life", player="p2", value=1)
    monkeypatch.setattr(engine, "RANDOM_STEPS", frozenset({*engine.RANDOM_STEPS, "rules_mana"}))
    act(s, "p1", type="repeat_sequence", count=count, times=10)
    assert s.state.rules.winner == "p1" and "repeated the sequence ×1" in last_log(s)


# -- finding 3: Yawgmoth's Will exiles a card sacrificed to pay a mana ability's cost --------------------------------------------------
def test_yawgmoths_will_exiles_a_lotus_petal_sacrificed_for_mana(cards):
    """"If a card would be put into your graveyard from anywhere this turn, exile that card instead." (614.1a) applies to a cost paid
    while activating a mana ability (605.3b, 602.2b → 601.2h) as to any other move to the graveyard."""
    s = build(cards, ["Yawgmoth's Will", "Lotus Petal", "Shock"])
    put(s, "Lotus Petal")
    to_hand(s, "Yawgmoth's Will")
    mana(s, B=3)
    act(s, "p1", type="cast_spell", card_id=card_named(s, "Yawgmoth's Will").id)
    by_hand_until(s, lambda: not s.state.zones.get("stack"))
    petal = card_named(s, "Lotus Petal")
    act(s, "p1", type="activate_ability", card_id=petal.id, ability=0)
    for _ in range(3):
        d = s.state.rules.decision
        if d is None:
            break
        act(s, "p1", type="choose", decision_id=d.id, option_ids=[d.options[0].id])
    assert pool(s) == 1
    assert s.state.cards[petal.id].zone == "p1:exile"
    check(s)


def test_rest_in_peace_exiles_a_lotus_petal_sacrificed_for_mana(cards):
    """The same root: every zone-change replacement applies to a mana ability's sacrifice (Rest in Peace, 614.1a); a card no replacement
    applies to still goes to its owner's graveyard in the same step."""
    s = build(cards, ["Rest in Peace", "Lotus Petal"])
    petal = card_named(s, "Lotus Petal")
    put(s, "Lotus Petal")
    act(s, "p1", type="activate_ability", card_id=petal.id, ability=0)
    for _ in range(3):
        if (d := s.state.rules.decision) is None:
            break
        act(s, "p1", type="choose", decision_id=d.id, option_ids=[d.options[0].id])
    assert s.state.cards[petal.id].zone == "p1:graveyard"  # (nothing replaces it yet)
    act(s, "p1", type="move", card_ids=[petal.id], to={"zone": "battlefield", "player": "p1"})
    put(s, "Rest in Peace")
    act(s, "p1", type="activate_ability", card_id=petal.id, ability=0)
    for _ in range(3):
        if (d := s.state.rules.decision) is None:
            break
        act(s, "p1", type="choose", decision_id=d.id, option_ids=[d.options[0].id])
    assert s.state.cards[petal.id].zone == "p1:exile" and pool(s) == 2
    check(s)


# -- finding 4: a spell cast from a graveyard is not its own target -----------------------------------------------------------------
def test_cling_to_dust_cast_by_escape_cannot_target_itself(cards):
    """Cling to Dust ("Exile target card from a graveyard.") cast with escape from Alice's graveyard: it is on the stack as its targets are
    chosen (601.2a, 601.2c), and a spell is never its own target (115.5). The other graveyard cards are offered; itself is neither
    offered nor accepted."""
    from app.game.errors import ActionError

    s = build(cards, ["Cling to Dust"], forests=12)
    cling = card_named(s, "Cling to Dust")
    forests = [c.id for c in s.state.cards.values() if c.name == "Forest" and c.owner == "p1"][:7]
    act(s, "p1", type="move", card_ids=[cling.id, *forests], to={"zone": "graveyard", "player": "p1"})
    mana(s, B=4)
    with pytest.raises(ActionError):
        act(s, "p1", type="cast_spell", card_id=cling.id, targets=[cling.id])
    act(s, "p1", type="cast_spell", card_id=cling.id)
    d = s.state.rules.decision
    assert d is not None and cling.id not in {o.id for o in d.options} and forests[0] in {o.id for o in d.options}
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[forests[0]])
    for _ in range(5):  # (escape's "exile five other cards from your graveyard")
        if (d := s.state.rules.decision) is None:
            break
        act(s, "p1", type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][:max(d.min_choices, d.max_choices or 1)])
    by_hand_until(s, lambda: not s.state.zones.get("stack"))
    assert s.state.cards[forests[0]].zone == "p1:exile" and s.state.cards[cling.id].zone == "p1:graveyard"  # (escape: back to the graveyard)
    check(s)


# -- finding 5: Repeat never walks the player out of the step it began in ---------------------------------------------------------------
def test_repeat_refuses_passes_alone_and_stops_before_leaving_the_step(cards):
    """Passing priority alone isn't a loop (RESOLVE / PASS UNTIL let the stack resolve), and an iteration whose passes would end the step
    (500.2: all pass with an empty stack) is undone: the repeat stays in the step it began in, and the mana in the pool stays (500.4)."""
    from app.game.errors import ActionError

    s = build(cards, ["Seething Song"])
    songs = [card_named(s, "Seething Song").id]
    act(s, "p1", type="move", card_ids=songs, to={"zone": "hand", "player": "p1"})
    act(s, "p1", type="set_prefs", hold_priority=True)
    mana(s, R=3)
    act(s, "p1", type="cast_spell", card_id=songs[0])
    act(s, "p1", type="pass_priority")  # (Seething Song resolves: five red, still Alice's main phase)
    assert s.state.turn.phase == "main1" and pool(s) == 5 and not s.state.zones.get("stack")
    with pytest.raises(ActionError, match="Passing priority alone"):
        act(s, "p1", type="repeat_sequence", count=1, times=100)
    act(s, "p1", type="pass_priority")  # (by hand: the main phase ends)
    phase = s.state.turn.phase
    assert phase != "main1"
    mana(s, R=3)
    act(s, "p1", type="move", card_ids=[songs[0]], to={"zone": "hand", "player": "p1"})  # (the recorded cast's card, back in hand)
    with pytest.raises(ActionError, match="it would end this step"):  # (cast, pass: resolves; pass: the step would end)
        act(s, "p1", type="repeat_sequence", count=3, times=5)
    assert s.state.turn.phase == phase and pool(s) == 3 and s.state.cards[songs[0]].zone == "p1:hand"
    check(s)


# -- finding 8: a hasty token isn't hinted as summoning sick -------------------------------------------------------------------------
def test_a_molten_duplication_token_with_haste_is_not_hinted_summoning_sick(cards):
    """Molten Duplication's token "gains haste until end of turn" (302.6: it may use {T} abilities at once); the hint reads the permanent as
    it is now (its derived characteristics), so the hasty Llanowar Elves token isn't listed, and it taps for mana."""
    s = build(cards, ["Molten Duplication", "Llanowar Elves"])
    elves = card_named(s, "Llanowar Elves")
    to_hand(s, "Molten Duplication", "Llanowar Elves")
    mana(s, G=1, R=2)
    act(s, "p1", type="cast_spell", card_id=elves.id)
    by_hand_until(s, lambda: not s.state.zones.get("stack"))
    act(s, "p1", type="cast_spell", card_id=card_named(s, "Molten Duplication").id, targets=[elves.id])
    by_hand_until(s, lambda: not s.state.zones.get("stack"))
    token = next(c for c in s.state.cards.values() if c.name == "Llanowar Elves" and c.is_token and c.zone == "p1:battlefield")
    sick = s.view("p1")["rules"]["hints"]["summoning_sick"]
    assert elves.id in sick and token.id not in sick  # (the card itself has no haste)
    act(s, "p1", type="activate_ability", card_id=token.id, ability=0)
    assert s.state.cards[token.id].tapped
    check(s)


# -- finding 6: a loop of answers (Dualcaster Mage + Twinflame) ------------------------------------------------------------------------
def dualcasters(s):
    return [c.id for c in s.state.cards.values() if c.name == "Dualcaster Mage" and c.zone == "p1:battlefield"]


def dualcaster_iteration(s, twinflame):
    """One loop by hand: the new Dualcaster Mage's trigger targets Twinflame (601.2c), it resolves (a copy of Twinflame, 707.10), the copy
    gets the newest Dualcaster Mage as its new target (707.10c), and resolves: a token copy of it enters, and its trigger asks again."""
    d = s.state.rules.decision
    assert d is not None and twinflame in {o.id for o in d.options}, d and d.prompt
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[twinflame])
    for _ in range(10):
        d = s.state.rules.decision
        if d is not None:
            break
        act(s, "p1", type="pass_priority")
    assert d is not None and "keep its target" in d.prompt, d and d.prompt
    newest = dualcasters(s)[-1]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[newest])
    for _ in range(10):
        if s.state.rules.decision is not None:
            break
        act(s, "p1", type="pass_priority")
    return newest


def test_repeat_carries_a_loop_of_answers_to_the_newest_dualcaster_token(cards):
    """Twinflame on the stack, Dualcaster Mage flashed in: each Dualcaster's trigger copies Twinflame and the copy targets the newest
    Dualcaster (a new object each time, 400.7), whose token copy triggers again. Done twice by hand, the two answers are repeated ×5
    from the question they begin with; each repeated copy targets the token the previous iteration made, not an older one."""
    s = build(cards, ["Twinflame", "Dualcaster Mage", "Llanowar Elves"])
    put(s, "Llanowar Elves")
    to_hand(s, "Twinflame", "Dualcaster Mage")
    mana(s, R=6)
    act(s, "p1", type="set_prefs", hold_priority=True)
    twinflame, mage = card_named(s, "Twinflame"), card_named(s, "Dualcaster Mage")
    act(s, "p1", type="cast_spell", card_id=twinflame.id, targets=[card_named(s, "Llanowar Elves").id], target_counts=[1])
    act(s, "p1", type="cast_spell", card_id=mage.id)
    act(s, "p1", type="set_prefs", hold_priority=False)
    for _ in range(5):
        if s.state.rules.decision is not None:
            break
        act(s, "p1", type="pass_priority")
    chosen = [dualcaster_iteration(s, twinflame.id) for _ in range(2)]
    assert chosen[0] == mage.id and s.state.cards[chosen[1]].is_token
    recent = s.state.rules.recent["p1"]
    count = len(recent) - max(i for i, p in enumerate(recent) if p["type"] == "choose" and p["option_ids"] == [twinflame.id])
    # (the token the recorded answer named is gone: what each repeated answer names is the token the iteration before made, 400.7)
    act(s, "p1", type="move", card_ids=[chosen[1]], to={"zone": "exile", "player": "p1"})
    before = dualcasters(s)
    act(s, "p1", type="repeat_sequence", count=count, times=5)
    assert "repeated the sequence ×5" in last_log(s) and "stopped" not in last_log(s)
    made = [cid for cid in dualcasters(s) if cid not in before]
    assert len(made) == 5
    d = s.state.rules.decision  # (the newest token's trigger asks its target: the next iteration's first question)
    assert d is not None and twinflame.id in {o.id for o in d.options}
    check(s)


def test_a_loop_of_answers_is_repeated_only_while_its_question_is_asked(cards):
    from app.game.errors import ActionError

    s = build(cards, ["Twinflame", "Dualcaster Mage", "Llanowar Elves"])
    put(s, "Llanowar Elves")
    to_hand(s, "Twinflame", "Dualcaster Mage")
    mana(s, R=6)
    act(s, "p1", type="set_prefs", hold_priority=True)
    twinflame, mage = card_named(s, "Twinflame"), card_named(s, "Dualcaster Mage")
    act(s, "p1", type="cast_spell", card_id=twinflame.id, targets=[card_named(s, "Llanowar Elves").id], target_counts=[1])
    act(s, "p1", type="cast_spell", card_id=mage.id)
    act(s, "p1", type="set_prefs", hold_priority=False)
    for _ in range(5):
        if s.state.rules.decision is not None:
            break
        act(s, "p1", type="pass_priority")
    dualcaster_iteration(s, twinflame.id)
    d = s.state.rules.decision
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[twinflame.id])  # (and then keep the copy's target: the loop ends)
    for _ in range(10):
        if (d := s.state.rules.decision) is not None:
            act(s, "p1", type="choose", decision_id=d.id, option_ids=["keep"])
            continue
        if not s.state.zones.get("stack"):
            break
        act(s, "p1", type="pass_priority")
    recent = s.state.rules.recent["p1"]
    count = len(recent) - max(i for i, p in enumerate(recent) if p["type"] == "choose" and p["option_ids"] == [twinflame.id])
    with pytest.raises(ActionError, match="while its first question is asked"):
        act(s, "p1", type="repeat_sequence", count=count, times=3)


# -- review: a loop may span steps (732.2a) -------------------------------------------------------------------------------------------
def test_repeat_carries_an_extra_combat_loop_across_steps(cards):
    """Aggravated Assault + Sword of Feast and Famine on Llanowar Elves: activate in a main phase (an additional combat and main phase
    follow, 505.1a), attack, the Sword untaps the lands, and the loop ends in the next main phase, where the recorded run ended. Each
    repeated iteration crosses the combat steps and ends there too, so it is kept."""
    s = build(cards, ["Aggravated Assault", "Sword of Feast and Famine", "Llanowar Elves", *["Mountain"] * 5], forests=12)
    put(s, "Aggravated Assault", "Sword of Feast and Famine", "Llanowar Elves")
    lands = [c.id for c in s.state.cards.values() if c.owner == "p1" and c.name == "Mountain"] +         [c.id for c in s.state.cards.values() if c.owner == "p1" and c.name == "Forest" and c.zone == "p1:library"][:2]
    act(s, "p1", type="move", card_ids=lands, to={"zone": "battlefield", "player": "p1"})
    bob_hand = s.state.zones.get("p2:hand", [])
    if bob_hand:  # (nothing for the Sword's discard to ask Bob: the loop is Alice's alone)
        act(s, "p2", type="move", card_ids=list(bob_hand), to={"zone": "library", "player": "p2"})
    act(s, "p2", type="set_prefs", response="off")  # (Bob lets everything resolve)
    for _ in range(60):  # (to Alice's next turn: the Elves have been under her control since its start, 302.6)
        if s.state.turn.active_player == "p1" and s.state.turn.number > 1 and s.state.turn.phase == "main1":
            break
        if (d := s.state.rules.decision) is not None:
            act(s, d.player, type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][:max(d.min_choices, 0)])
            continue
        act(s, s.state.rules.priority, type="pass_priority")
    assert s.state.turn.active_player == "p1" and s.state.turn.phase == "main1"
    bob_hand = s.state.zones.get("p2:hand", [])
    if bob_hand:
        act(s, "p2", type="move", card_ids=list(bob_hand), to={"zone": "library", "player": "p2"})
    elves, sword = card_named(s, "Llanowar Elves"), card_named(s, "Sword of Feast and Famine")
    act(s, "p1", type="activate_ability", card_id=sword.id, ability=2, targets=[elves.id])  # (Equip {2})
    by_hand_until(s, lambda: not s.state.zones.get("stack"))
    assert s.state.cards[sword.id].attached_to == elves.id

    def loop():
        act(s, "p1", type="activate_ability", card_id=card_named(s, "Aggravated Assault").id, ability=0)
        for _ in range(30):
            d = s.state.rules.decision
            if d is not None and d.kind == "declare_attackers":
                act(s, "p1", type="declare_attackers", attackers=[{"card_id": elves.id, "target": "p2"}])
                break
            assert d is None, d.prompt
            act(s, "p1", type="pass_priority")
        by_hand_until(s, lambda: s.state.turn.phase == "main2" and s.state.rules.priority == "p1" and not s.state.zones.get("stack"))

    loop()
    loop()
    life = s.state.players["p2"].life
    recent = s.state.rules.recent["p1"]
    count = len(recent) - max(i for i, p in enumerate(recent) if p["type"] == "activate_ability")
    act(s, "p1", type="repeat_sequence", count=count, times=3)
    assert "repeated the sequence ×3" in last_log(s) and "stopped" not in last_log(s)
    assert s.state.players["p2"].life == life - 9 and s.state.turn.phase == "main2"
    check(s)


# -- review: stand-ins only in a loop of answers; an action loop keeps answering the same object -----------------------------------------
def test_an_action_loop_answers_the_same_object_while_it_is_still_offered(cards, monkeypatch):
    """The Dualcaster loop played stopping at every priority: [pass, copy's new target X, pass, trigger's target Twinflame] starts with an action
    (a pass), so it is an ordinary action loop: each repeated answer names X again, the token the recorded answer named, still on the
    battlefield (as before loops of answers existed), not the token the previous iteration made."""
    from app.rules import engine

    s = build(cards, ["Twinflame", "Dualcaster Mage", "Llanowar Elves"])
    put(s, "Llanowar Elves")
    to_hand(s, "Twinflame", "Dualcaster Mage")
    mana(s, R=6)
    act(s, "p1", type="set_prefs", hold_priority=True)
    twinflame, mage = card_named(s, "Twinflame"), card_named(s, "Dualcaster Mage")
    act(s, "p1", type="cast_spell", card_id=twinflame.id, targets=[card_named(s, "Llanowar Elves").id], target_counts=[1])
    act(s, "p1", type="cast_spell", card_id=mage.id)
    act(s, "p1", type="set_prefs", response="on", auto_resolve_own_triggers="off")  # (a pass by hand for each object: recorded)
    targets = []
    for _ in range(40):  # (by hand: three copies, each targeting the newest Dualcaster)
        d = s.state.rules.decision
        if d is None:
            act(s, "p1", type="pass_priority")
        elif "keep its target" in d.prompt:
            targets.append(dualcasters(s)[-1])
            act(s, "p1", type="choose", decision_id=d.id, option_ids=[targets[-1]])
        else:
            act(s, "p1", type="choose", decision_id=d.id, option_ids=[twinflame.id])
            if len(targets) == 3:
                break
    recent = s.state.rules.recent["p1"]
    seq = recent[-4:]  # (pass: the trigger resolves; its copy targets X; pass: a token enters; its trigger targets Twinflame)
    assert [p["type"] for p in seq] == ["pass_priority", "choose", "pass_priority", "choose"] and seq[1]["option_ids"] == [targets[-1]]
    answered = []
    real = engine.INTENTS["choose"]
    monkeypatch.setitem(engine.INTENTS, "choose", lambda plan, a: (answered.append(list(a.option_ids)), real(plan, a))[1])
    act(s, "p1", type="repeat_sequence", count=len(seq), times=3)
    assert "repeated the sequence ×3" in last_log(s)
    assert [ids for ids in answered if ids != [twinflame.id]] == [[targets[-1]]] * 3 and targets[-1] in s.state.cards


# -- review: the question a recorded answer is compared with is not its words ----------------------------------------------------------
def test_the_question_key_ignores_names_in_the_prompt(cards):
    """A prompt names objects and players that may change from one iteration to the next; the key is the kind, the rules step, the
    source's name, how many answers and the options that are words ("keep"), so the same question with another name is the same question,
    and another step is not."""
    from app.game.rules_state import Decision, DecisionOption
    from app.rules import engine
    from app.rules.plan import Plan

    s = build(cards, ["Twinflame"])
    plan = Plan(s.state, "p1", cards, None)
    tw = card_named(s, "Twinflame").id

    def ask(prompt, step="copy_target", opts=("keep", "abc123def456")):
        return Decision(id="d", player="p1", kind="choose_one", prompt=prompt, source_id=tw, resume={"step": step},
                        options=[DecisionOption(id=o, label=o) for o in opts])
    same = engine.question_key(ask("Copy of Twinflame: target Dualcaster Mage (Alice's token 7)"), plan)
    assert same == engine.question_key(ask("Copy of Twinflame: target Goblin (Bob's token 12)", opts=("keep", "ffff0000aaaa")), plan)
    assert same != engine.question_key(ask("Copy of Twinflame: target Dualcaster Mage", step="cast_target"), plan)
    assert same != engine.question_key(ask("Copy of Twinflame: target Dualcaster Mage", opts=("abc123def456",)), plan)


def test_a_recorded_answer_without_its_question_still_repeats(cards):
    """Older data: recorded answers have no question key ("q"); the loop of answers repeats as before, compared by its options only."""
    s = build(cards, ["Twinflame", "Dualcaster Mage", "Llanowar Elves"])
    put(s, "Llanowar Elves")
    to_hand(s, "Twinflame", "Dualcaster Mage")
    mana(s, R=6)
    act(s, "p1", type="set_prefs", hold_priority=True)
    twinflame, mage = card_named(s, "Twinflame"), card_named(s, "Dualcaster Mage")
    act(s, "p1", type="cast_spell", card_id=twinflame.id, targets=[card_named(s, "Llanowar Elves").id], target_counts=[1])
    act(s, "p1", type="cast_spell", card_id=mage.id)
    act(s, "p1", type="set_prefs", hold_priority=False)
    by_hand_until(s, lambda: s.state.rules.decision is not None)
    for _ in range(2):
        dualcaster_iteration(s, twinflame.id)
    for p in s.state.rules.recent["p1"]:
        p.pop("q", None)
    recent = s.state.rules.recent["p1"]
    count = len(recent) - max(i for i, p in enumerate(recent) if p["type"] == "choose" and p["option_ids"] == [twinflame.id])
    act(s, "p1", type="repeat_sequence", count=count, times=3)
    assert "repeated the sequence ×3" in last_log(s) and "stopped" not in last_log(s)


# -- review: edges of the fixes ---------------------------------------------------------------------------------------------------------
def test_a_token_sacrificed_for_mana_under_rest_in_peace_leaves_nothing_behind(cards):
    """A Treasure sacrificed for its mana under Rest in Peace (or Yawgmoth's Will): a token, it ceases to exist (111.7, 704.5d), with no
    card left in a graveyard or in exile and no stray move step."""
    s = build(cards, ["Rest in Peace", "Big Score", "Shock", "Yawgmoth's Will"])
    put(s, "Rest in Peace")
    to_hand(s, "Big Score", "Shock")
    mana(s, R=4)
    act(s, "p1", type="cast_spell", card_id=card_named(s, "Big Score").id)
    for _ in range(10):
        if (d := s.state.rules.decision) is not None:
            act(s, "p1", type="choose", decision_id=d.id, option_ids=[o.id for o in d.options][:max(d.min_choices, 1)])
        elif s.state.zones.get("stack"):
            act(s, "p1", type="pass_priority")
        else:
            break
    treasures = [c.id for c in s.state.cards.values() if c.name == "Treasure" and c.zone == "p1:battlefield"]
    assert len(treasures) == 2
    exiled = list(s.state.zones.get("p1:exile", []))
    steps = len(s.history.to_dict()["actions"])
    act(s, "p1", type="activate_ability", card_id=treasures[0], ability=0)
    for _ in range(3):
        if (d := s.state.rules.decision) is None:
            break
        act(s, "p1", type="choose", decision_id=d.id, option_ids=[d.options[0].id])
    assert treasures[0] not in s.state.cards and pool(s) == 1
    assert s.state.zones.get("p1:exile", []) == exiled and not s.state.zones.get("p1:graveyard")
    assert len(s.history.to_dict()["actions"]) > steps
    check(s)


def test_an_ability_may_still_target_its_own_source(cards):
    """115.5 is about a spell targeting itself: an activated ability on the stack may target the permanent it came from (Spikeshot Elder
    dealing damage to itself)."""
    s = build(cards, ["Spikeshot Elder"])
    put(s, "Spikeshot Elder")
    elder = card_named(s, "Spikeshot Elder")
    mana(s, R=3)
    act(s, "p1", type="activate_ability", card_id=elder.id, ability=0, targets=[elder.id])
    by_hand_until(s, lambda: not s.state.zones.get("stack"))
    assert s.state.cards[elder.id].damage == 1 or s.state.cards[elder.id].zone == "p1:graveyard"
    check(s)


def test_a_copy_of_a_spell_may_target_the_original(cards):
    """A copy of Reiterate (Dualcaster Mage's trigger) is a different spell from the Reiterate it copies: the original is one of the new
    targets it may choose (707.10c; 115.5 forbids only the copy itself)."""
    s = build(cards, ["Seething Song", "Reiterate", "Dualcaster Mage"])
    to_hand(s, "Seething Song", "Reiterate", "Dualcaster Mage")
    act(s, "p1", type="set_prefs", hold_priority=True)
    mana(s, R=12)
    song, reiterate, mage = card_named(s, "Seething Song"), card_named(s, "Reiterate"), card_named(s, "Dualcaster Mage")
    act(s, "p1", type="cast_spell", card_id=song.id)
    act(s, "p1", type="cast_spell", card_id=reiterate.id, targets=[song.id])
    act(s, "p1", type="cast_spell", card_id=mage.id)
    for _ in range(10):
        d = s.state.rules.decision
        if d is None:
            act(s, "p1", type="pass_priority")
            continue
        if "keep its target" in d.prompt:
            break
        act(s, "p1", type="choose", decision_id=d.id, option_ids=[reiterate.id])  # (the trigger copies Reiterate)
    offered = {o.id for o in d.options}
    assert reiterate.id in offered
    copy = next(cid for cid in s.state.zones["stack"] if s.state.cards[cid].name == "Reiterate" and cid != reiterate.id)
    assert copy not in offered
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[reiterate.id])
    check(s)


def test_a_stand_in_that_is_not_offered_stops_the_repeat_cleanly(cards):
    """The loop of answers' stand-in (the token the last iteration made) is no longer there to choose: Repeat stops before doing anything,
    and the table is as it was."""
    from app.game.errors import ActionError

    s = build(cards, ["Twinflame", "Dualcaster Mage", "Llanowar Elves"])
    put(s, "Llanowar Elves")
    to_hand(s, "Twinflame", "Dualcaster Mage")
    mana(s, R=6)
    act(s, "p1", type="set_prefs", hold_priority=True)
    twinflame, mage = card_named(s, "Twinflame"), card_named(s, "Dualcaster Mage")
    act(s, "p1", type="cast_spell", card_id=twinflame.id, targets=[card_named(s, "Llanowar Elves").id], target_counts=[1])
    act(s, "p1", type="cast_spell", card_id=mage.id)
    act(s, "p1", type="set_prefs", hold_priority=False)
    by_hand_until(s, lambda: s.state.rules.decision is not None)
    for _ in range(2):
        dualcaster_iteration(s, twinflame.id)
    newest = dualcasters(s)[-1]
    act(s, "p1", type="move", card_ids=[newest], to={"zone": "exile", "player": "p1"})
    recent = s.state.rules.recent["p1"]
    count = len(recent) - max(i for i, p in enumerate(recent) if p["type"] == "choose" and p["option_ids"] == [twinflame.id])
    before = s.state.model_dump(mode="json")
    with pytest.raises(ActionError, match="it needed a different choice"):
        act(s, "p1", type="repeat_sequence", count=count, times=3)
    assert s.state.model_dump(mode="json") == before


def test_the_question_key_ignores_how_many_answers_it_takes(cards):
    """The number of triggers to order or cards to choose may grow with the board from one iteration to the next: not part of the key."""
    from app.game.rules_state import Decision, DecisionOption
    from app.rules import engine
    from app.rules.plan import Plan

    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)

    def ask(n):
        return Decision(id="d", player="p1", kind="order", prompt=f"Order your {n} triggered abilities", resume={"step": "order_triggers"},
                        min_choices=n, max_choices=n, options=[DecisionOption(id=f"t{k:011d}", label="x") for k in range(n)])
    assert engine.question_key(ask(3), plan) == engine.question_key(ask(82), plan)


# -- review 2: which target a recorded answer was given for ------------------------------------------------------------------------------
def test_each_target_question_is_keyed_by_its_position(cards):
    """Two target questions of one spell share their kind, step and source (Wing Puncture's "target creature you control" and "target
    creature with flying"; a copy's "keep or choose a new one" for each target, 707.10c, where one with a single legal option is skipped).
    The key carries which target is asked (601.2c), so a recorded answer to the first never answers the second."""
    from app.game.rules_state import Decision, DecisionOption
    from app.rules import engine
    from app.rules.plan import Plan

    s = build(cards, ["Wing Puncture"])
    plan = Plan(s.state, "p1", cards, None)
    wp = card_named(s, "Wing Puncture").id

    def ask(step, **resume):
        return Decision(id="d", player="p1", kind="choose_cards", prompt="Choose 1 target", source_id=wp, resume={"step": step, **resume},
                        options=[DecisionOption(id="abc123def456", label="x")])
    first = engine.question_key(ask("cast_group", intent={"targets": []}, counts=[]), plan)
    assert first != engine.question_key(ask("cast_group", intent={"targets": ["abc123def456"]}, counts=[1]), plan)
    assert first == engine.question_key(ask("cast_group", intent={"targets": []}, counts=[]), plan)
    assert engine.question_key(ask("copy_target", picks=[]), plan) != engine.question_key(ask("copy_target", picks=["keep"]), plan)


def test_a_two_target_spell_loop_still_repeats(cards):
    """Wing Puncture cast and both its targets answered by hand, then repeated (the card put back in hand): each answer meets the question
    at its own position."""
    s = build(cards, ["Wing Puncture", "Birds of Paradise", "Birds of Paradise"], ["Birds of Paradise"])
    birds = [c.id for c in s.state.cards.values() if c.name == "Birds of Paradise" and c.owner == "p1"]
    theirs = card_named(s, "Birds of Paradise", "p2")
    act(s, "p1", type="move", card_ids=birds, to={"zone": "battlefield", "player": "p1"})
    act(s, "p2", type="move", card_ids=[theirs.id], to={"zone": "battlefield", "player": "p2"})
    puncture = card_named(s, "Wing Puncture")
    to_hand(s, "Wing Puncture")
    mana(s, G=1)
    act(s, "p1", type="cast_spell", card_id=puncture.id)
    for pick in (birds[0], theirs.id):
        d = s.state.rules.decision
        assert d is not None and pick in {o.id for o in d.options}
        act(s, "p1", type="choose", decision_id=d.id, option_ids=[pick])
    by_hand_until(s, lambda: not s.state.zones.get("stack"))
    to_hand(s, "Wing Puncture")
    mana(s, G=1)
    act(s, "p1", type="repeat_sequence", count=3, times=1)
    assert "repeated the sequence ×1" in last_log(s) and "stopped" not in last_log(s)
    check(s)


def test_the_question_key_never_holds_a_face_down_sources_name(cards):
    """A question about a face-down permanent (morph, manifest: 708.2, its name hidden from others) keeps no name in the recorded key:
    the rules state never holds a hidden name, even the player's own record."""
    from app.game.rules_state import Decision
    from app.rules import engine
    from app.rules.plan import Plan

    s = build(cards, ["Llanowar Elves"])
    put(s, "Llanowar Elves")
    plan = Plan(s.state, "p1", cards, None)
    elves = plan.state.cards[card_named(s, "Llanowar Elves").id]
    d = Decision(id="d", player="p1", kind="confirm", prompt="?", source_id=elves.id, resume={"step": "may"}, options=[])
    assert "Llanowar Elves" in engine.question_key(d, plan)
    elves.face_down = True
    assert "Llanowar Elves" not in engine.question_key(d, plan)
