# Table Version Counter Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Big boards and long loops stop re-reading the whole table to learn whether a cached answer still holds: every write to the
table or its rules state moves a version stamp, and `Plan._mark`, `layers.statics` and `layers._table_key` compare stamps instead.

**Architecture:** A new module `app/game/version.py` holds process-wide write counters. Every pydantic model of the game state
(`state.py`, `rules_state.py` and any model nested in them) subclasses `version.Tracked`: attribute assignment bumps a counter, and
list/dict/set field values become tracking containers that bump on mutation. The stamp is global (any write anywhere moves it), which
can only make a cache miss more often, never serve a stale answer. A shadow mode keeps today's content comparisons beside the stamps
and raises on any disagreement; it is on in the test suite and the determinism script.

**Tech Stack:** Python 3.12, pydantic 2.14.3, pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-table-version-counter-design.md`

## Global Constraints

- Project policy `.claude/skills/fyodor-game-development/SKILL.md` binds every task.
- Same results, byte for byte: every game, replay and save identical to today. No change to save or replay format; no change to what any rule derives.
- The version stamp is private: never saved, never sent, never in `model_dump`/`model_dump_json` output.
- Anti-goal: a missed version change. When shadow mode finds a miss that can't be closed generally, stop and report (status BLOCKED), don't patch case by case.
- The global content-keyed caches shared across games (`_STATIC_CACHE`, `_COND_CACHE`, `_RECIPES_JSON`) stay as they are.
- No new dependency, no new broad `except`.
- Environment: from `backend`, `PYTHONPATH` = this worktree's `backend`, Python `C:\Users\littl\Desktop\FyodorSource\Fyodor-main\backend\.venv\Scripts\python.exe`, `-m pytest <files> -q -n 2 -p no:cacheprovider`. At most 2 Python processes at once. Never run the full backend suite (the controller does). mypy base: 304 errors (`mypy app tools`), no new ones; `ruff check` no new errors.
- Commits: `git commit -F <message file>`, ending with the `Co-Authored-By` and `Claude-Session` lines the dispatch gives. Never push.

## Decisions made here (builder rulings on "left to the builder")

- **One global stamp, three kinds.** `version.LOUD` (any write not listed below), `version.WATCHED` (writes to `read_pass.WATCHED` RulesState fields and `read_pass.WATCHED_LOG` TurnLog fields), `version.IGNORED` (writes to `plan.MARK_IGNORES` RulesState fields and to `GameState.log`). A container takes the kind of the field it sits in, and nested containers inherit it; a model nested inside a WATCHED/IGNORED field still bumps LOUD from its own fields (conservative).
- **Uses:** `_mark` compares LOUD only (WATCHED fields keep today's per-field check, `read_pass.unchanged`; IGNORED fields stay ignored, as today). `statics` and `_table_key` compare (LOUD, WATCHED).
- **Construction does not bump** (a new object changes no existing table); putting it into a table does.
- **`_derive`** gets the gain through `statics` and `_table_key`; no new per-object cache outside read passes (the kept read pass's `sc.derived` already serves that once `_mark` stops failing).
- **Memos are keyed by table identity**, never content; not carried into copies (`scratch_copy`, `model_copy`), not saved.

## Review Focus

1. A write through an alias of a nested container (`log = r.turn_log; log.facts.append(x)`; `d = r.unlocked.setdefault(k, []); d.append(x)`) — expected: the stamp moves. (Task 1 `test_alias_writes_bump`, `test_setdefault_value_is_tracked`.)
2. A state rebuilt rather than changed (load, undo, `rules_sync`, sandbox, replay from history) — expected: no memo of the old table is served for the new one. (Task 3 `test_new_table_object_has_no_memo`.)
3. A scratch copy (pickle round trip) or a deep `model_copy` — expected: its containers still track, and writes to the copy move the stamp; save JSON byte-identical. (Task 2 `test_copies_keep_tracking`, `test_save_json_identical`.)
4. A model built with `model_construct` or a container slipped in through `__dict__` (ops.rewrite) — expected: still tracked; the census test finds any untracked container left in a played game. (Task 2 `test_census_after_a_game`.)
5. Two tables in one process (two games, or a table and its probe copy) — expected: a write to either only ever makes the other miss, never hit stale. (Task 3 `test_write_elsewhere_only_misses`.)

---

### Task 1: The version module and tracking containers

**Files:**
- Create: `backend/app/game/version.py`
- Test: `backend/tests/test_version_tracking.py` (new)

**Interfaces:**
- Produces in `app.game.version`:
  - `LOUD: int = 0`, `WATCHED: int = 1`, `IGNORED: int = 2`.
  - `bump(kind: int = LOUD) -> None` — sets that kind's current value to the next number of one process-wide `itertools.count` (thread-safe enough: two racing bumps both differ from the old value).
  - `stamp(*kinds: int) -> tuple[int, ...]` — the current values of the kinds asked for.
  - `SHADOW: bool` — `True` when env `FYODOR_VERSION_SHADOW=1` at import; tests set it (Task 3).
  - `class Missed(AssertionError)` — raised by shadow checks.
  - `class TList(list)`, `class TDict(dict)`, `class TSet(set)` — each carries a `kind` slot; every mutating method (`append`, `extend`, `insert`, `pop`, `remove`, `clear`, `sort`, `reverse`, `__setitem__`, `__delitem__`, `__iadd__`, `__imul__`; dict: `update`, `setdefault`, `popitem`, `__ior__`; set: `add`, `discard`, `update`, `difference_update`, `intersection_update`, `symmetric_difference_update`, the in-place operators) bumps `kind` and wraps any list/dict/set value it stores.
  - `track(value: Any, kind: int) -> Any` — `value` with every list/dict/set inside it (recursively, through tuples' contents left alone) turned into its tracking type in place where possible; already-tracked containers get `kind` set if it is louder (LOUD < WATCHED < IGNORED by value: lower wins). Does not bump.
  - `quiet(cls: type, names: Iterable[str], kind: int) -> None` — registers fields of a Tracked class as WATCHED or IGNORED.
  - `class Tracked(BaseModel)` — `__setattr__` bumps the field's kind (from `quiet`, else LOUD) then stores `track(value, kind)`; `model_post_init` tracks every list/dict/set field value without bumping. Private attributes (`_departed`, …) do not bump.

- [ ] **Step 1: Write the failing tests** in `tests/test_version_tracking.py`:

```python
from app.game import version as v

class M(v.Tracked):
    xs: list[int] = []
    d: dict[str, list[str]] = {}
    s: set[str] = set()
    n: int = 0
    q: list[int] = []

v.quiet(M, ["q"], v.IGNORED)

def moved(fn, kind=v.LOUD):
    before = v.stamp(kind); fn(); return v.stamp(kind) != before

def test_construction_does_not_bump():
    assert not moved(lambda: M(xs=[1], d={"a": ["b"]}))

def test_every_write_bumps():
    m = M()
    assert moved(lambda: setattr(m, "n", 1))
    assert moved(lambda: m.xs.append(1))
    assert moved(lambda: m.xs.__setitem__(0, 2))
    assert moved(lambda: m.xs.pop())
    assert moved(lambda: m.d.__setitem__("a", []))
    assert moved(lambda: m.d["a"].append("x"))       # the stored value was wrapped
    assert moved(lambda: m.s.add("x"))
    assert moved(lambda: m.d.pop("a"))

def test_setdefault_value_is_tracked():
    m = M(); lst = m.d.setdefault("k", [])
    assert isinstance(lst, v.TList) and moved(lambda: lst.append("y"))

def test_alias_writes_bump():
    m = M(d={"a": ["b"]}); alias = m.d["a"]
    assert moved(lambda: alias.append("c"))

def test_quiet_field_bumps_its_own_kind():
    m = M()
    assert not moved(lambda: m.q.append(1), v.LOUD)
    assert moved(lambda: m.q.append(1), v.IGNORED)

def test_assigned_plain_list_becomes_tracked():
    m = M(); m.xs = [1, [2]]
    assert isinstance(m.xs, v.TList) and isinstance(m.xs[1], v.TList)

def test_tracked_containers_serialise_and_compare_as_plain():
    m = M(xs=[1, 2], d={"a": ["b"]}, s={"x"})
    assert m.model_dump() == {"xs": [1, 2], "d": {"a": ["b"]}, "s": {"x"}, "n": 0, "q": []}
    assert m.model_dump_json() == M.model_construct(**{"xs": [1, 2], "d": {"a": ["b"]}, "s": {"x"}, "n": 0, "q": []}).model_dump_json()
    assert m.xs == [1, 2] and type(m.model_dump()["xs"]) is list
```

- [ ] **Step 2: Run** `tests/test_version_tracking.py`; expect `ImportError` / `ModuleNotFoundError: app.game.version`.
- [ ] **Step 3: Implement `version.py`** per the Interfaces. Pickling: give the containers a `__reduce_ex__` that rebuilds them without calling the bumping methods (a scratch copy must not pay a Python call per element; time it against a plain list on a 10,000-element pickle round trip and keep it within 1.5×).
- [ ] **Step 4: Run** `tests/test_version_tracking.py`; expect all pass. Add `test_pickle_round_trip_keeps_kind_and_tracking` (pickle `M(q=[1], d={"a": ["b"]})`, unpickled `q` is a `TList` of kind IGNORED, `d["a"]` a `TList`, and an append to it moves LOUD) and run again.
- [ ] **Step 5: Commit** ("Version stamps: a write counter and tracking containers").

### Task 2: Every game-state model tracks its writes; the table's chokepoints bump

**Files:**
- Modify: `backend/app/game/state.py` (all 40 `BaseModel` classes → `version.Tracked`), `backend/app/game/rules_state.py` (all 68), and every other module whose models are reachable from `GameState`'s field annotations (e.g. `app/game/mana_cost_templates.py` `ForetellCostReceipt`); register quiet fields: `GameState.log` IGNORED here.
- Modify: `backend/app/rules/plan.py` (next to `read_pass.watch(RulesState, TurnLog)`: `version.quiet(RulesState, MARK_IGNORES, IGNORED)`, `version.quiet(RulesState, read_pass.WATCHED, WATCHED)`, `version.quiet(TurnLog, read_pass.WATCHED_LOG, WATCHED)`; `scratch_copy`'s two `__dict__["log"]` writes store `version.track(..., IGNORED)`).
- Modify: `backend/app/rules/read_pass.py` (`_Watched.__set__` stores `track(value, WATCHED)` and bumps WATCHED: the descriptor is consulted before pydantic's setattr on some paths).
- Modify: `backend/app/game/ops.py` (`rewrite`: each `v.__dict__[field] = sub(x)` bumps LOUD and stores tracked; `renumber`: bump LOUD).
- Modify: table chokepoints — `engine.apply`, `Plan._do` (steps not in `UNREAD_STEPS`), `handlers/rules.replay_steps` (per step), `handlers/rules.rules_sync`, `token_stacks._probe` (on entry and exit), and wherever a table is rebuilt (load, undo rebuild, sandbox: find them by `GameState.model_validate` / `RulesState.model_validate` in `app/game` and `app/multiplayer`): each `version.bump(LOUD)`.
- Test: `backend/tests/test_version_tracking.py` (extend)

**Interfaces:**
- Consumes: Task 1's `version` API.
- Produces: every list/dict/set reachable from a `GameState` is a tracking container, so any write to the table or its rules state moves `version.stamp(LOUD)` unless the field is registered WATCHED/IGNORED.

- [ ] **Step 1: Write the failing tests** (extend `tests/test_version_tracking.py`), using the file-level helper `moved` from Task 1 and the repo's usual table fixture (see `tests/test_rules_*` files for building a started game with rules automation on):
  - `test_rules_state_writes_bump`: on a started game's `state.rules`: `r.turn_log.facts.append(...)` moves WATCHED not LOUD; `r.priority = ...` moves IGNORED not LOUD; `r.effects.append(...)` moves LOUD; `log = r.turn_log; log.gained["p1"] = 1` moves LOUD.
  - `test_table_writes_bump`: `state.cards[cid].tapped = True`, `state.zones[z].append(cid)`, `state.players[p].life -= 1` each move LOUD; `state.log.append(entry)` moves IGNORED only.
  - `test_every_state_model_is_tracked`: walk `GameState.model_fields` annotations recursively (through `list`, `dict`, `Optional`, unions, `Annotated`); every `BaseModel` subclass found is a `version.Tracked` subclass.
  - `test_census_after_a_game`: play the scenario of an existing long replay test (pick one that casts, attacks, makes tokens and saves/loads); walk the final `GameState` (fields and nested models/containers); every list/dict/set found is a `TList`/`TDict`/`TSet`. Same walk after `scratch_copy(state)`, `state.model_copy(deep=True)` and `GameState.model_validate_json(state.model_dump_json())`.
  - `test_copies_keep_tracking`: an append to a container of a `scratch_copy` moves LOUD and leaves the original's content unchanged.
  - `test_save_json_identical`: for that game, the sha256 of `state.model_dump_json()` equals the digest recorded before any model changed (Step 2), written into the test as a constant.
  - `test_ops_rewrite_keeps_tracking`: `ops.rewrite` on a model holding a set and a dict moves LOUD and leaves them tracked.
- [ ] **Step 2: Before changing any model, record** the save-JSON digest(s) for `test_save_json_identical` and the replay digests of the tests named in Step 6 at BASE; then run the new tests; expect `test_every_state_model_is_tracked`, census, and the bump tests to fail.
- [ ] **Step 3: Implement** the model changes, quiet registrations and chokepoint bumps listed under Files. A model that already defines `model_post_init` calls `super().model_post_init(...)`. `model_construct` call sites in `app/` (grep) get their containers tracked (`Tracked` overrides `model_construct` to track after building).
- [ ] **Step 4: Run** the new tests; expect pass.
- [ ] **Step 5: Run** the state/save/replay tests: `grep -l "replay_matches\|model_dump_json\|scratch_copy" tests/*.py | head -40` plus `tests/test_rules_playtest*.py`; expect all pass. Then a timing check: `scratchpad\gapsG2\bench.py warden 80` before (at BASE) and after; report both. A slowdown over 10% here is a finding to report (DONE_WITH_CONCERNS), not to hide.
- [ ] **Step 6: mypy / ruff** — no new errors.
- [ ] **Step 7: Commit** ("Version stamps: every game-state model and container reports its writes").

### Task 3: Kept read passes compare stamps (`_mark`), with shadow checks

**Files:**
- Modify: `backend/app/rules/plan.py` (`do`, `_do`, `reading`, `_mark`; remove `Plan.writes`)
- Modify: `backend/tests/conftest.py` (set `version.SHADOW = True` at import)
- Test: `backend/tests/test_version_mark.py` (new)

**Interfaces:**
- Consumes: Task 1–2 (`version.stamp(LOUD)`, `version.SHADOW`, `version.Missed`).
- Produces: `Plan._mark() -> tuple[Any, ...] | None` = `(id(self.state), *version.stamp(LOUD))`, `None` as today below `READ_REUSE_FROM`. `Plan._content_mark() -> tuple[Any, ...]` = today's comparison without the writes count: `(id(self.state), _RULES_JSON.to_json(r, exclude=MARK_EXCLUDES, warnings=False), tuple(p.model_dump_json() for p in self.state.players.values()), <cards/zones/turn JSON>)`, computed only in shadow mode. `self._kept = (mark, sc, content_mark_or_None)`.
- Shadow rule in `reading`: when `kept[0] == mark` (stamp says unchanged) and `SHADOW`, compute `_content_mark()`; if it differs from the kept one, raise `version.Missed` naming the first differing rules field (compare field by field), or "players"/"cards"/"zones"/"turn".

- [ ] **Step 1: Write the failing tests** in `tests/test_version_mark.py` on a table of at least `READ_REUSE_FROM` objects (the repo's big-board fixtures in `tests/test_rules_big_board*.py` or the `perf_*` style setup):
  - `test_kept_pass_reused_without_writes`: two `with plan.reading()` blocks with no write between: the second enters the same `ReadPass` object.
  - `test_kept_pass_dropped_after_alias_write`: between the blocks, `log = plan.rules.turn_log; log.gained["p1"] = 3`: a new pass.
  - `test_kept_pass_survives_ignored_write`: between them, `plan.rules.priority = <other player>` and a `rules_log` step: the same pass.
  - `test_shadow_catches_a_hidden_write`: with `SHADOW` on, replace `plan.rules.__dict__["effects"]` with a new plain list holding one more effect (a raw dict write: no bump); the next `reading()` raises `version.Missed` naming `effects`.
  - `test_write_elsewhere_only_misses`: a write to a second, unrelated table between the blocks gives a new pass (never an error, never stale).
- [ ] **Step 2: Run them**; expect the shadow and ignored-write tests to fail.
- [ ] **Step 3: Implement** per the Interfaces; delete `Plan.writes` and its increments; keep the `UNREAD_STEPS` meaning (a `rules_log` step writes only `state.log`, IGNORED). Set `version.SHADOW = True` in `tests/conftest.py`.
- [ ] **Step 4: Run** `tests/test_version_mark.py tests/test_version_tracking.py` and every test file that mentions `reading(` or `read_pass` (`grep -l`); expect pass. Any `version.Missed` here is a miss to close generally (a container or model left untracked, a write path Task 2 missed) — fix it in the tracking layer, never by adding a bump at the one call site; if it can't be closed generally, stop with BLOCKED.
- [ ] **Step 5: mypy / ruff**; **commit** ("Kept read passes compare version stamps; shadow mode checks them").

### Task 4: `statics` and `_table_key` reuse their answer while the stamp holds

**Files:**
- Modify: `backend/app/rules/layers.py` (`statics` around line 213, `_table_key` around line 530)
- Test: `backend/tests/test_version_statics.py` (new)

**Interfaces:**
- Consumes: `version.stamp(LOUD, WATCHED)`, `version.SHADOW`, `version.Missed`.
- Produces in `layers.py`:
  - `_statics_key(state: GameState, info: CardInfo) -> tuple` — today's `key_all` computation moved out of `statics` unchanged.
  - `_table_key(state)` — memoised per table object while `stamp(LOUD, WATCHED)` is unchanged; never for a prospective probe (`_T.probe` naming this state), where it computes as today.
  - `statics(state, info)` — after today's early returns (probe, solving, memo, read pass), a per-table memo `(stamp, info, key_all, tkey, table)` is served when the table object, `info` (identity) and stamp match. Only when `settled()` or `_T.memo` is this derivation's (as today's read-pass rule allows).
  - Memo storage: keyed by table identity (`id(state)` with an identity check against a held reference), at most one entry per table, dropped for copies (`scratch_copy` and `model_copy` must not carry it: keep it outside the model, or reset it in both).
  - Shadow: when the memo is served and `SHADOW`, recompute `_statics_key` and `_table_key` the old way; raise `version.Missed` if either differs from the memo's.

- [ ] **Step 1: Write the failing tests** in `tests/test_version_statics.py`, on a table with an anthem (e.g. Glorious Anthem) and a conditional static (e.g. a "as long as you control …" card from the fixtures):
  - `test_statics_key_computed_once_per_stamp`: count `_statics_key` calls (monkeypatch a counting wrapper): two `statics(state, info)` calls with no write → 1 call; after `state.cards[x].tapped = True` → 2.
  - `test_table_key_follows_watched_writes`: `plan.rules.turn_log.facts.append(...)` makes `_table_key` recompute (it reads `len(log.facts)`).
  - `test_new_table_object_has_no_memo`: `GameState.model_validate_json(state.model_dump_json())` and `scratch_copy(state)` each compute their own key on first call.
  - `test_shadow_catches_a_hidden_table_write`: with `SHADOW` on, a raw `state.cards[x].__dict__["controller"] = "p2"` (no bump) then `statics(state, info)` raises `version.Missed`.
  - `test_derived_power_same_as_today`: the anthem's creature's derived power/toughness across a sequence (cast anthem, tap, add counter, anthem leaves) equals the values asserted today in the anthem's existing test.
- [ ] **Step 2: Run them**; expect the call-count and shadow tests to fail.
- [ ] **Step 3: Implement** per the Interfaces.
- [ ] **Step 4: Run** `tests/test_version_*.py` and `grep -l "layers\|statics\|derive" tests/test_rules_*.py | head -80` in two halves; expect pass. A `version.Missed` follows Task 3 Step 4's rule.
- [ ] **Step 5: mypy / ruff**; **commit** ("Statics and table keys reuse their answer while the version stamp holds").

### Task 5: Proof — same results, and faster

**Files:**
- Modify: `docs/superpowers/specs/2026-11-30-table-version-counter-design.md` (append "Results": the table below)
- No product code unless a check fails (then: report BLOCKED with the evidence; the controller decides).

**Interfaces:**
- Consumes: the branch after Task 4; scratchpad scripts `gapsG2\determinism.py`, `gapsG2\cmp.py`, `gapsG2\bench.py`, `deck-playtest-3\perf_kiki.py`, `deck-playtest-3\perf_dr.py`, `deck-playtest-3\repro_worldgorger.py`, `deck-playtest-3\repro_misc.py` (scratchpad = `C:\Users\littl\AppData\Local\Temp\claude\C--Users-littl-Desktop-FyodorSource\a2bf3190-c01b-44b7-8f5a-12e294088a9f\scratchpad`).

- [ ] **Step 1: Determinism at BASE** (the commit before Task 1; check it out into a temporary `git worktree add` folder in the scratchpad, remove it afterwards): `determinism.py det_base.json` and the same with `DET_NOKEEP=1`.
- [ ] **Step 2: Determinism at HEAD** with `FYODOR_VERSION_SHADOW=1`: `det_head.json`, and with `DET_NOKEEP=1`. `cmp.py` of base vs head and keep vs nokeep: every digest identical (table, log, history). Any difference → BLOCKED.
- [ ] **Step 3: Timings** at BASE and HEAD (shadow off), one process at a time: `bench.py warden 80`, `bench.py repeat_reload 100`, `perf_kiki.py`, `perf_dr.py`, `repro_worldgorger.py 40`, `repro_misc.py sword`. Record seconds in a table (case, base, head, change).
- [ ] **Step 4: Append the Results** to the design doc; **commit** ("Version counter: determinism and timing results").

The controller then runs the full backend suite (shadow on via conftest) and the whole-branch review.

---

## Amendments after the research wave (2026-11-30) — binding; they override the task text above

Sources: how Forge and XMage do it (recompute at fixed checkpoints, no caches), engine practice (Salsa revisions, Bevy change ticks,
dirty flags, SQLAlchemy mutable tracking), and a read-only audit of this code against the plan.

**Task 1**
- A1. A plain list/dict/set can't be converted in place: `track` returns a tracking *copy*; the caller stores the copy. Say so in its docstring.
- A2. `TDict.setdefault` bumps only when it inserts a key (it is used as a read: `rules/history.py:302`, `rules/wave110m_cards.py:274`). `pop`/`discard`/`remove`/`clear` on a missing key or an empty container need not bump.
- A3. Coverage test `test_every_mutating_method_is_overridden`: for each of list, dict, set, every name in `dir(base)` that mutates (list it explicitly in the test; fail on any name in `dir(base)` that is neither in the mutating list nor in an explicit read-only list) is defined on the tracking subclass itself.
- A4. `track` goes into `Tracked` models too: a model placed in a WATCHED/IGNORED field or container takes that kind for its own field writes (instance-level kind, lower value wins if it is ever placed somewhere louder; kept through pickle and copies). Test: an item of an IGNORED list field, `item.flag = True` moves IGNORED, not LOUD; the same item then appended to a LOUD list moves LOUD on its next write.
- A5. `Tracked` overrides `model_copy` so that `update=` values are tracked (pydantic writes them into `__dict__` and never calls `model_post_init`); `model_copy(deep=True)`, `copy.copy`, `copy.deepcopy` and pickle keep tracking types and kinds (tests for each).
- A6. Replace Step 3's pickle timing rule with: no Python call per element on unpickle; cost per container measured in Task 2.

**Task 2**
- A7. `ForetellCostReceipt` is a frozen dataclass: leave it alone. The "every model is tracked" test covers pydantic models only and asserts that any non-pydantic value type reachable from the state is immutable (frozen dataclass, str, int, bool, float, None, tuple of those).
- A8. Drop the `_Watched.__set__` change (pydantic's `__setattr__` writes `__dict__` itself; the hook in `Tracked.__setattr__` is the one place).
- A9. `Plan.writes` stays in this task (removed in Task 3 with all its users).
- A10. New test `test_reading_the_table_writes_nothing`: on a board of 60+ permanents with an anthem and a conditional static, `derive` of every card, `statics`, `_table_key`, a full `rules/view` hints pass and `scratch_copy` leave `version.stamp(LOUD, WATCHED)` unchanged. (Objects built outside a table during a derivation must not bump: construction never does; fix any that does in the tracking layer.)
- A11. New test `test_views_hold_plain_types`: a player view (`multiplayer/view_delta.py` input) contains only exact `list`/`dict` containers.
- A12. **Cost gate.** Step 5's timing covers, at BASE and after: `scratch_copy` of a 300-permanent table (mean of 20), `RulesState.model_validate` of its dumped rules (what `rules_sync` does on every intent), and `bench.py warden 80`. Report all three. More than 10% slower on any → status DONE_WITH_CONCERNS with the numbers; the controller decides before Task 3 starts.

**Task 3**
- A13. `Plan.writes` has other readers: `rules/read_pass.py` `card_fact` (≈154-159) and `effects_by_object` (≈188-197), `rules/world_durations80.py:38-40`, and `rules/token_stacks.py:1202` (`_forget_probe` sets it). All move to `version.stamp(LOUD, WATCHED)`; `_forget_probe` bumps LOUD. Tests: `card_fact` and `effects_by_object` give a fresh answer after a card write and after `r.effects.append` inside one read pass; the world-duration cache still hits when nothing was written (count calls).
- A14. `read_pass.unchanged(sc)` returns True at once when the WATCHED stamp is what it was when the pass was last checked; in shadow mode it still compares and raises `version.Missed` on a difference.
- A15. `_content_mark()` includes cards, zones and turn (today they are covered only through `writes`).

**Task 4**
- A16. Memo storage: a module-level map `id(state) → (weakref to state, memo)`, bounded (drop the oldest beyond 16), outside the model so no copy carries it.

**Task 5**
- A17. Also run the playtest `repro_*.py` scripts and a 4-player pod game (`pod.py`, one seed) at HEAD with `FYODOR_VERSION_SHADOW=1`: any `version.Missed` → BLOCKED.

**Why still this design:** Forge and XMage avoid stale answers by recomputing everything at fixed checkpoints and are not fast on big
boards; Fyodor already derives on demand behind content-compared caches, and this replaces only the comparison. The known danger of
write tracking (one missed path) is answered by self-reporting state plus the census, coverage and shadow checks above.
