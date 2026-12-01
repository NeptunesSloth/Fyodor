"""Gaps G2 (playtest deck-playtest-3, finding 3): speed-ups that keep every answer exactly as before.

* ``recent_born`` and ``auto_passed`` (stamps the end of an intent and a pass write) are WATCHED: a kept read pass that never read them
  outlives their change, one that read them does not;
* the same play with kept read passes and without any gives the same table, log and history (the kept passes are an optimisation only)."""

from __future__ import annotations

from app.rules import layers, read_pass
from app.rules import plan as plan_mod
from app.rules.plan import Plan
from tests.game_helpers import act
from tests.test_rules_big_boards_round3 import big_table, insect
from tools import soak


def test_recent_born_and_auto_passed_are_watched_stamps(cards):
    assert {"recent_born", "auto_passed"} <= read_pass.WATCHED
    s = big_table(cards)
    plan = Plan(s.state, "p1", s.cards, None)
    bug = insect(plan)
    with plan.reading() as first:
        assert plan.ch(bug).toughness == "1"
    assert first.seen is not None and "recent_born" not in first.seen and "auto_passed" not in first.seen
    plan.rules.recent_born["p1"] = [["x"]]  # what engine.remember_intent writes as an intent ends
    plan.rules.auto_passed.append("p2")  # what a pass taken for a player writes (response_call)
    with plan.reading() as again:
        assert again is first
        assert plan.rules.auto_passed == ["p2"]  # read while the kept pass is open: noted in it
    assert "auto_passed" in first.seen
    plan.rules.auto_passed.append("p3")
    with plan.reading() as third:
        assert third is not first  # a pass that read it does not outlive its change
        assert plan.ch(bug).toughness == "1"


def _timeless(v):
    """``v`` without its wall-clock times (soak.CLOCK_KEYS), at every depth."""
    if isinstance(v, dict):
        return {k: _timeless(x) for k, x in v.items() if k not in soak.CLOCK_KEYS}
    return [_timeless(x) for x in v] if isinstance(v, list) else v


def _play(cards, monkeypatch, keep: bool):
    if not keep:
        monkeypatch.setattr(plan_mod, "READ_REUSE_FROM", 10 ** 9)
    count = {"n": 0}
    real = layers._derive

    def counting(*a, **k):
        count["n"] += 1
        return real(*a, **k)

    monkeypatch.setattr(layers, "_derive", counting)
    with soak.deterministic(1):  # (the same new ids and shuffles in both runs)
        s = big_table(cards)
        for _ in range(3):  # passes through the steps of the turn, each an intent on a table of READ_REUSE_FROM+ objects
            act(s, s.state.rules.priority, type="pass_priority")
    monkeypatch.undo()
    actions = _timeless([a.model_dump(mode="json") for a in s.history.actions])
    return soak.table_digest(s.state), actions, len(s.state.log), count["n"]


def test_kept_passes_change_no_outcome(cards, monkeypatch):
    kept = _play(cards, monkeypatch, True)
    none = _play(cards, monkeypatch, False)
    assert kept[:3] == none[:3]  # the table (log included, wall-clock times left out) and every recorded action
    assert kept[3] < none[3]  # (and the kept passes do save derivations)


# -- the scratch copy shares the log's entries (gaps G2, playtest 3a) ------------------------------------------------------------------
def test_the_scratch_copy_shares_the_log_entries_and_a_fold_copies_them(cards):
    from app.game import actions as A
    from app.game.handlers.rules import rules_log
    from app.rules.plan import scratch_copy

    s = big_table(cards)
    state = s.state
    for i in range(3):
        rules_log(state, A.RulesLog(actor="p1", text=f"line {i}"))
    copy = scratch_copy(state)
    assert copy.log is not state.log and copy.log == state.log
    assert all(a is b for a, b in zip(copy.log, state.log, strict=True))  # (the entries are shared, not pickled again)
    assert copy.cards is not state.cards and copy.rules is not state.rules  # (everything else is copied as before)
    assert copy.model_dump_json() == state.model_dump_json()
    was = state.model_dump_json()
    rules_log(copy, A.RulesLog(actor="p1", text="summary", fold=2))  # folds the two lines before it, on the copy only
    assert [e.folded for e in copy.log[-3:]] == [True, True, False]
    assert not any(e.folded for e in state.log) and state.model_dump_json() == was  # the table the copy was made of is unchanged


# -- a reader outside a derivation reads the pass's statics table (gaps G2, playtest 3d) ----------------------------------------------
def test_a_reader_outside_a_derivation_reads_the_statics_table_of_the_pass(cards, monkeypatch):
    s = big_table(cards)
    plan = Plan(s.state, "p1", s.cards, None)
    bug = insect(plan)
    fresh = layers.statics(plan.state, plan.info)  # (no pass: worked out)
    keys = {"n": 0}
    real = layers._recipes_json

    def counting(recipes):
        keys["n"] += 1
        return real(recipes)

    monkeypatch.setattr(layers, "_recipes_json", counting)
    with plan.reading() as sc:
        plan.ch(bug)  # a derivation keeps the table in the pass
        assert sc.table is not None
        assert layers.statics(plan.state, plan.info) is sc.table  # read again outside a derivation: the pass's table, no key worked out
        assert keys["n"] == 1
        assert sc.table == fresh
    layers.statics(plan.state, plan.info)  # outside the pass: worked out again, as before
    assert keys["n"] == 2


# -- per-object records of a loop are WATCHED (gaps G2, playtest 3f) -----------------------------------------------------------------
def test_the_records_a_loop_grows_are_watched(cards):
    from app.game.rules_state import RulesState, TurnLog

    grown = {"last_attached_hosts", "crafted_materials", "noted_mana", "exiled_with", "entry_life_origins", "aura_links"}
    assert grown <= read_pass.WATCHED and all(isinstance(RulesState.__dict__[n], read_pass._Watched) for n in grown)
    logged = {"left", "entered_graveyard", "left_graveyard", "left_graveyard_creature110o", "casts"}
    assert logged <= read_pass.WATCHED_LOG and all(isinstance(TurnLog.__dict__[n], read_pass._Watched) for n in logged)
    s = big_table(cards)
    plan = Plan(s.state, "p1", s.cards, None)
    bug = insect(plan)
    with plan.reading() as first:
        plan.ch(bug)
    plan.rules.turn_log.left_graveyard.append("p1")  # a record no kept answer read: the pass outlives it
    plan.rules.entry_life_origins.append("x")
    with plan.reading() as again:
        assert again is first
        assert plan.rules.last_turn_log.left_graveyard == []  # read now (either turn log: one key): noted
    plan.rules.last_turn_log.left_graveyard.append("p2")
    with plan.reading() as third:
        assert third is not first


# -- a loaded save replays its history once (gaps G2, playtest 3c) ---------------------------------------------------------------------
def test_loading_a_save_replays_its_history_once(cards, monkeypatch):
    import json

    from app.game import engine
    from app.storage.saves import load_payload

    with soak.deterministic(2):
        s = big_table(cards)
        for _ in range(3):
            act(s, s.state.rules.priority, type="pass_priority")
    payload = json.loads(json.dumps({"state": s.state.model_dump(mode="json"), "history": s.history.to_dict()}))
    n = len(s.history.actions)
    assert 0 < n < 20  # (no periodic snapshot: before, the load replayed every action twice)
    applied = {"n": 0}
    real = engine.apply

    def counting(state, action):
        applied["n"] += 1
        return real(state, action)

    monkeypatch.setattr(engine, "apply", counting)
    state, history = load_payload(payload)
    assert history is not None and applied["n"] == n  # (replayed once, and found to lead to the saved table)
    assert state.model_dump(mode="json") == s.state.model_dump(mode="json")
    assert history.state_at(history.cursor).model_dump(mode="json") == s.state.model_dump(mode="json")
    monkeypatch.undo()
    back, _ = history.undo()  # undo after a load still rebuilds the table one action back, by replay from the base
    assert back.seq == s.state.seq - 1


# -- the cast-id cache reads ``casts`` through the watch (gaps G2, review 6 item 1) ------------------------------------------------------
def _cast_note(plan, spell: str):
    from app.game.rules_state import CastNote

    plan.rules.turn_log.turn = plan.state.turn.number  # (this turn's log: history.log_for)
    plan.rules.turn_log.casts.append(CastNote(player="p1", object_id=spell, types=["Creature"]))
    plan.rules.turn_log._cast_ids = None


def test_a_kept_pass_that_read_the_cast_id_cache_notes_casts(cards):
    from app.rules import history

    s = big_table(cards)
    plan = Plan(s.state, "p1", s.cards, None)
    bug = insect(plan)
    _cast_note(plan, "spell-1")
    assert plan.rules.turn_log.cast_ids() == set()  # (the cache is filled before the pass: a read of it alone must still note casts)
    with plan.reading() as first:
        plan.ch(bug)
        assert plan.rules.turn_log.cast_ids() == set()
    assert first.seen is not None and "log.casts" in first.seen
    history.note_became(plan, "spell-1", "perm-1")  # changes ``casts`` in place, outside any step (engine: a spell resolved)
    with plan.reading() as again:
        assert again is not first  # a pass that read the cache does not outlive the change
        assert plan.rules.turn_log.cast_ids() == {"perm-1"}


# -- the statics table key reads what each cast became (gaps G2, review 6 item 2) -----------------------------------------------------
def test_the_table_key_changes_when_a_cast_note_becomes_a_permanent(cards):
    s = big_table(cards)
    plan = Plan(s.state, "p1", s.cards, None)
    _cast_note(plan, "spell-1")
    before = layers._table_key(plan.state)
    note = plan.rules.turn_log.casts[-1]
    note.became = "perm-1"  # what history.note_became writes in place as the spell resolves (608.3)
    plan.rules.turn_log._cast_ids = None
    after = layers._table_key(plan.state)
    assert after != before  # ("~ was cast this turn" answers differently: never served the verdict cached under the old key)
    note.became = None
    plan.rules.turn_log._cast_ids = None
    assert layers._table_key(plan.state) == before
