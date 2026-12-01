"""Playtest of a Vivi Ornitier deck: damage from a source that left (LKI), Vivi's mana ability (copied, its split, X = 0), Treasure
payments, and REPEAT over trigger-order prompts. Real Oracle text; replay and a save/load round trip (wave9c_kit.check) after each."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.cards.importer import build_database
from tests.fixtures.cards import card, fixture_cards
from tests.game_helpers import act
from tests.wave9c_kit import build, card_named, check, mana

VIVI = "Vivi Ornitier"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture()
def card_db(settings):
    base = {c["name"]: c for c in fixture_cards()}
    extra = [*json.loads((FIXTURES / "rakdos_loops_cards.json").read_text(encoding="utf-8")),
             *json.loads((FIXTURES / "vivi_loops_cards.json").read_text(encoding="utf-8"))]
    for i, c in enumerate(extra):
        base[c["name"]] = card(c["name"], set_code="vvl", number=str(i), **{k: v for k, v in c.items() if k != "name"})
    settings.ensure_dirs()
    build_database(base.values(), settings.cards_db_path, meta={"bulk_type": "test"})
    return settings.cards_db_path


def put(s, *names, pid="p1"):
    for name in names:
        c = card_named(s, name, pid)
        act(s, pid, type="move", card_ids=[c.id], to={"zone": "battlefield", "player": pid})


def to_hand(s, *names):
    for name in names:
        c = card_named(s, name)
        act(s, "p1", type="move", card_ids=[c.id], to={"zone": "hand", "player": "p1"})


def pool(s, pid="p1"):
    p = s.state.players[pid]
    return sum(p.mana.values()) + len(p.mana_units)


def answer(s, pick, limit=40):
    """Pass and answer (``pick(d)`` the option ids) until the stack is empty."""
    for _ in range(limit):
        d = s.state.rules.decision
        if d is not None:
            act(s, d.player, type="choose", decision_id=d.id, option_ids=pick(d))
        elif s.state.zones.get("stack"):
            act(s, s.state.rules.priority, type="pass_priority")
        else:
            return
    raise AssertionError("never settled")


# -- finding 1: a damage source that left deals its damage as it last existed ------------------------------------------------------------
def test_vivis_ping_is_dealt_after_vivi_was_blinked(cards):
    """Opt cast with Vivi Ornitier and Displacer Kitten out: Vivi's trigger goes on the stack first, the Kitten's on top blinks Vivi (a new
    object, 400.7). Vivi's trigger still deals 1 damage to each opponent, Vivi as it last existed being the source (113.7a, 608.2h); only
    the +1/+1 counter has no object to go on."""
    s = build(cards, [VIVI, "Displacer Kitten", "Opt"])
    put(s, VIVI, "Displacer Kitten")
    to_hand(s, "Opt")
    vivi = card_named(s, VIVI)
    mana(s, U=1)
    life = s.state.players["p2"].life
    act(s, "p1", type="cast_spell", card_id=card_named(s, "Opt").id)

    def pick(d):
        if d.kind == "order":
            vivi_first = [o.id for o in d.options if "Vivi" in (o.label or "")] + [o.id for o in d.options if "Kitten" in (o.label or "")]
            return vivi_first
        if "Displacer Kitten" in (d.prompt or "") and any(o.id == vivi.id for o in d.options):
            return [vivi.id]
        return [d.options[0].id] if d.options and d.min_choices else []
    answer(s, pick)
    assert s.state.cards[vivi.id].zone == "p1:battlefield" and not s.state.cards[vivi.id].counters.get("+1/+1")
    assert s.state.players["p2"].life == life - 1
    check(s)


# -- finding 5: a copied "X is this permanent's power" reads the permanent that now has it -------------------------------------------------
def mana_ability_index(s, cid):
    from app.rules.plan import Plan

    ch = Plan(s.state, "p1", s.cards, None).ch(s.state.cards[cid])
    return next(a.index for a in ch.abilities if "Add X mana" in a.text), ch.pt[0] if ch.pt else 0


def test_marvin_and_quicksilver_elemental_use_vivis_mana_ability_with_their_own_power(cards):
    """Marvin, Murderous Mimic has Vivi Ornitier's activated abilities; Quicksilver Elemental gains them. The copied ability reads "where X
    is this permanent's power" (the name becomes the copier's, 707.9 / 113.2): X is the power of the permanent that activates it."""
    s = build(cards, [VIVI, "Marvin, Murderous Mimic", "Quicksilver Elemental"])
    put(s, VIVI, "Marvin, Murderous Mimic", "Quicksilver Elemental")
    marvin, qe, vivi = card_named(s, "Marvin, Murderous Mimic"), card_named(s, "Quicksilver Elemental"), card_named(s, VIVI)
    index, power = mana_ability_index(s, marvin.id)
    before = pool(s)
    act(s, "p1", type="activate_ability", card_id=marvin.id, ability=index)
    answer(s, lambda d: [d.options[0].id])
    assert pool(s) == before + power and power > 0
    mana(s, U=1)
    act(s, "p1", type="activate_ability", card_id=qe.id, ability=0, targets=[vivi.id])
    answer(s, lambda d: [d.options[0].id])
    index, power = mana_ability_index(s, qe.id)
    before = pool(s)
    act(s, "p1", type="activate_ability", card_id=qe.id, ability=index)
    answer(s, lambda d: [d.options[0].id])
    assert pool(s) == before + power and power > 0
    check(s)


# -- finding 6: Vivi's mana as a readable split; X = 0 ---------------------------------------------------------------------------------
def vivi_with_power(s, n):
    vivi = card_named(s, VIVI)
    put(s, VIVI)
    if n:
        act(s, "p1", type="counter", card_ids=[vivi.id], kind="+1/+1", delta=n)
    return vivi


def test_vivis_mana_split_is_asked_as_a_number_of_blue(cards):
    """X = 12: thirteen ways to split the mana (106.1, any combination of {U} and/or {R}). Each option says how many of each ("9 {U} + 3
    {R}"), not twelve symbols, and the question carries the split (display "mana_split": the option for each number of {U}) so the table
    can ask for one number; any answerer that picks an option still answers it."""
    s = build(cards, [VIVI])
    vivi = vivi_with_power(s, 12)
    act(s, "p1", type="activate_ability", card_id=vivi.id, ability=0)
    d = s.state.rules.decision
    assert d is not None and len(d.options) == 13
    assert all(len(o.label) < 24 for o in d.options) and any(o.label == "9 {U} + 3 {R}" for o in d.options)
    split = d.display or {}
    assert split.get("kind") == "mana_split" and split.get("colors") == ["U", "R"] and split.get("total") == 12
    nine_blue = split["ids"][9]
    assert next(o.label for o in d.options if o.id == nine_blue) == "9 {U} + 3 {R}"
    act(s, "p1", type="choose", decision_id=d.id, option_ids=[nine_blue])
    assert s.state.players["p1"].mana.get("U", 0) + sum(1 for u in s.state.players["p1"].mana_units if u.sym == "U") == 9
    assert pool(s) == 12
    check(s)


def test_vivi_with_power_0_can_activate_its_mana_ability(cards):
    """X = 0 is a legal value (107.3, 605.3a: nothing stops the ability; it adds no mana) and the activation counts for "only once each
    turn" (602.5b)."""
    from app.game.errors import ActionError

    s = build(cards, [VIVI])
    vivi = vivi_with_power(s, 0)
    act(s, "p1", type="activate_ability", card_id=vivi.id, ability=0)
    assert s.state.rules.decision is None and pool(s) == 0
    act(s, "p1", type="counter", card_ids=[vivi.id], kind="+1/+1", delta=2)
    with pytest.raises(ActionError):
        act(s, "p1", type="activate_ability", card_id=vivi.id, ability=0)
    check(s)


# -- finding 4: trigger order across Repeat iterations, and "always use this order" ----------------------------------------------------
def vivi_kitten(cards, n_opt=2):
    s = build(cards, [VIVI, "Displacer Kitten", *["Opt"] * n_opt], forests=12)
    put(s, VIVI, "Displacer Kitten")
    for c in [c.id for c in s.state.cards.values() if c.name == "Opt" and c.owner == "p1"]:
        act(s, "p1", type="move", card_ids=[c], to={"zone": "hand", "player": "p1"})
    mana(s, U=n_opt)
    return s


def test_always_use_this_order_is_remembered_for_vivi_and_displacer_kitten(cards):
    """The order prompt of Vivi Ornitier's and Displacer Kitten's cast triggers (603.3b) can be remembered ("Always use this order"), and
    the next cast puts them on the stack in that order without asking."""
    s = vivi_kitten(cards)
    opts = [c.id for c in s.state.cards.values() if c.name == "Opt" and c.zone == "p1:hand"]
    act(s, "p1", type="cast_spell", card_id=opts[0])
    d = s.state.rules.decision
    assert d is not None and d.kind == "order"
    first = [o.id for o in d.options if "Vivi" in o.label] + [o.id for o in d.options if "Kitten" in o.label]
    act(s, "p1", type="choose", decision_id=d.id, option_ids=first, remember="always_order")
    answer(s, lambda d: [] if d.min_choices == 0 else [d.options[0].id])
    act(s, "p1", type="cast_spell", card_id=opts[1])
    d = s.state.rules.decision
    assert d is None or d.kind != "order"
    check(s)


def reiterate_loop(cards):
    """Ruby Medallion, Storm-Kiln Artist, Vivi Ornitier; Seething Song held on the stack; Reiterate with buyback copying it, by hand twice:
    each cast triggers Vivi and the Artist together (an order prompt, 603.3b), each copy the Artist again."""
    s = build(cards, [VIVI, "Storm-Kiln Artist", "Ruby Medallion", "Seething Song", "Reiterate"])
    put(s, VIVI, "Storm-Kiln Artist", "Ruby Medallion")
    to_hand(s, "Seething Song", "Reiterate")
    mana(s, R=8)
    act(s, "p1", type="set_prefs", hold_priority=True)
    song, reiterate = card_named(s, "Seething Song"), card_named(s, "Reiterate")
    vivi_first = lambda d: [o.id for o in d.options if "Vivi" in o.label] + [o.id for o in d.options if "Vivi" not in o.label]  # noqa: E731

    def settle():
        for _ in range(30):
            d = s.state.rules.decision
            if d is not None:
                act(s, "p1", type="choose", decision_id=d.id, option_ids=vivi_first(d) if d.kind == "order" else [d.options[0].id])
            elif s.state.zones["stack"] != [song.id]:
                act(s, "p1", type="pass_priority")
            else:
                return
        raise AssertionError("never settled")
    act(s, "p1", type="cast_spell", card_id=song.id)
    settle()
    for _ in range(2):
        act(s, "p1", type="cast_spell", card_id=reiterate.id, buyback=True, targets=[song.id])
        settle()
    recent = s.state.rules.recent["p1"]
    count = len(recent) - max(i for i, p in enumerate(recent) if p["type"] == "cast_spell")
    assert any(p["type"] == "choose" for p in recent[-count:])
    return s, count


def test_repeat_carries_the_trigger_order_over_to_each_iteration(cards):
    """The order prompt's options are the triggers of this iteration (new each time); the recorded answer is carried over by which
    abilities they are (their source and ability: Vivi Ornitier's first, the Artist's on top), so the loop repeats."""
    s, count = reiterate_loop(cards)
    life = s.state.players["p2"].life
    act(s, "p1", type="repeat_sequence", count=count, times=3)
    log = json.dumps(s.view("p1")["log"][-1], ensure_ascii=False)
    assert "repeated the sequence ×3" in log and "stopped" not in log
    assert s.state.players["p2"].life == life - 3
    check(s)


def test_a_library_order_says_only_a_trigger_order_is_remembered(cards):
    from app.game.errors import ActionError
    from app.game.rules_state import Decision, DecisionOption
    from app.rules import triggers
    from app.rules.plan import Plan

    s = build(cards)
    plan = Plan(s.state, "p1", cards, None)
    d = Decision(id="d", player="p1", kind="order", prompt="Put them back in any order", resume={"step": "order_library"},
                 options=[DecisionOption(id="a", label="Island"), DecisionOption(id="b", label="Island")], min_choices=2, max_choices=2)
    with pytest.raises(ActionError, match="Only the order of triggered abilities"):
        triggers.remember_order(plan, d, ["a", "b"])


# -- finding 2: paying from many Treasures reads the board once, not once per Treasure ----------------------------------------------------
TREASURE = {"name": "Treasure", "type_line": "Token Artifact — Treasure", "text": "{T}, Sacrifice this token: Add one mana of any color."}


def test_a_payment_from_many_treasures_reads_the_board_once(cards, monkeypatch):
    """30 Treasures and Storm-Kiln Artist (a "for each artifact you control" static): one cast paid from them reads the mana replacements
    on the battlefield once for the payment (not once per Treasure), and the statics' table key once per read pass (not once per derived
    object). The cast pays and resolves as before."""
    from app.rules import layers, mana_replace

    s = build(cards, ["Storm-Kiln Artist", "Opt"])
    put(s, "Storm-Kiln Artist")
    to_hand(s, "Opt")
    for _ in range(30):
        act(s, "p1", type="create_token", player="p1", token=TREASURE, stacked=False)
    calls = {"statics": 0, "key": 0}
    real_statics, real_key = mana_replace._statics_now, layers._table_key_now

    def statics(*a, **k):
        calls["statics"] += 1
        return real_statics(*a, **k)

    def key(*a, **k):
        calls["key"] += 1
        return real_key(*a, **k)
    monkeypatch.setattr(mana_replace, "_statics_now", statics)
    monkeypatch.setattr(layers, "_table_key_now", key)
    act(s, "p1", type="cast_spell", card_id=card_named(s, "Opt").id)
    assert sum(1 for c in s.state.cards.values() if c.name == "Treasure" and c.zone == "p1:battlefield") == 30  # (one paid, one made: magecraft)
    assert card_named(s, "Opt").zone != "p1:hand"
    assert calls["statics"] <= 5, calls
    assert calls["key"] <= 120, calls
    monkeypatch.undo()
    check(s)


# -- finding 3: what a long Repeat keeps -------------------------------------------------------------------------------------------------
def test_repeat_lets_go_of_events_already_looked_at(cards):
    """Each replayed intent starts as one sent by a player: the events already looked at for triggers are let go (603.2: they can't
    trigger anything any more), so a long Repeat doesn't carry every event of the turn."""
    from app.game import actions as A
    from app.rules import engine
    from app.rules.plan import Plan

    s, _count = reiterate_loop(cards)
    plan = Plan(s.state, "p1", cards, None)
    r = plan.rules
    assert any(e.batch <= r.trigger_batch for e in r.events)  # (the last intent's events, all looked at)
    engine.start_intent(plan, A.parse_action({"type": "pass_priority"}))
    assert all(e.batch > r.trigger_batch for e in r.events)


def test_a_bounce_of_no_commander_isnt_looked_ahead_for_903_9b(cards, monkeypatch):
    """903.9b's look ahead (a commander that a resolving instruction would put into a hand) copies the table; a bounce that names only
    objects that aren't commanders moves no commander, so nothing is looked ahead. One naming the commander still asks first."""
    from app.rules import effects, replacements
    from app.rules.plan import Plan

    s = build(cards, ["Llanowar Elves"])
    put(s, "Llanowar Elves")
    krenko = next(c for c in s.state.cards.values() if c.name == "Krenko, Mob Boss" and c.owner == "p1")
    act(s, "p1", type="move", card_ids=[krenko.id], to={"zone": "battlefield", "player": "p1"})
    plan = Plan(s.state, "p1", cards, None)
    elves = card_named(s, "Llanowar Elves")
    looked = []
    real = effects.PRIMITIVES["bounce"]
    monkeypatch.setitem(effects.PRIMITIVES, "bounce", lambda *a: (looked.append(1), real(*a))[1])
    e = {"do": "bounce", "who": "target"}
    ctx = {"controller": "p1", "targets": [{"id": elves.id, "object_id": plan.oid(elves.id)}], "next": 0, "effects": [e]}
    assert replacements.ask_903_9b_first(plan, ctx, e) is False and not looked
    ctx = {**ctx, "targets": [{"id": krenko.id, "object_id": plan.oid(krenko.id)}]}
    assert replacements.ask_903_9b_first(plan, ctx, e) is True and looked
    assert plan.rules.decision is not None and plan.rules.decision.player == "p1"
