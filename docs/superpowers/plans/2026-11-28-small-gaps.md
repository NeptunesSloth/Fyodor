# Small Gaps Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The turn clock aims harmful effects at opponents and helpful ones at the player's own side, and Pod stats groups a night's games.

**Architecture:** The computer opponent's harmful/helpful text check moves to a shared module that the clock's target ranking also uses. A result's night is read from its existing `game_id` (`<room id>` or `<room id>#<n>`); the frontend groups the history by it. No storage change.

**Tech Stack:** Python 3.12 / FastAPI / pytest (backend), React + TypeScript / vitest (frontend).

**Spec:** `docs/superpowers/specs/2026-11-28-small-gaps-design.md`

## Global Constraints

- Project policy `.claude/skills/fyodor-game-development/SKILL.md` binds every task; UI work also `.claude/skills/fyodor-ui-design/SKILL.md`.
- Server authoritative; no hidden information in any view.
- Every behaviour has a scenario test, `replay_matches` and a save/load round trip.
- The clock never makes a choice that eliminates or concedes for the timed-out player.
- Unknown effect: today's target order, unchanged.
- Reuse, don't duplicate: one shared harmful/helpful function for the bot and the clock; the bot's behaviour does not change.
- No storage change, no new dependency, no new broad `except`.
- Environment: no venv in this worktree. From `backend`: `$env:PYTHONPATH` = this worktree's `backend`, Python `C:\Users\littl\Desktop\FyodorSource\Fyodor-main\backend\.venv\Scripts\python.exe`, `-m pytest <files> -q -n 2 -p no:cacheprovider`. Never run the full backend suite (memory); the controller does.
- Commits: `git commit -F <message file>`, ending with the `Co-Authored-By` and `Claude-Session` lines the dispatch gives. Never push.

## Review Focus

1. Effect text that is both helpful and harmful to its target ("target player gains 2 life and discards a card", "target creature gets +2/+0 and is sacrificed at end of turn") — expected: not treated as helpful; today's order. (Task 1 test `test_mixed_text_is_unknown`.)
2. A harmful effect where the only options are the timed-out player and their own permanents — expected: the clock picks nothing and the table decides (`[]`), as today. (Task 1 test `test_harm_with_only_own_side_is_left_to_the_table`.)
3. A decision whose source card is gone or hidden (no text available) — expected: unknown, today's order, no exception. (Task 1 test `test_no_source_text_keeps_todays_order`.)
4. A table left open across several days, or a result deleted from the middle of a night — expected: one night whose heading shows the first and last date; game numbers keep their gaps; nothing crashes. (Task 2 test `groups a night that spans days and has a gap`.)
5. A `game_id` with no `#`, or with a non-numeric part after `#` (old or hand-made data) — expected: a night of its own, game 1. (Task 2 backend test `test_night_of_odd_game_ids`.)

---

### Task 1: The clock ranks targets by what the effect does

**Files:**
- Create: `backend/app/game/effect_kind.py`
- Modify: `backend/app/game/bot.py` (`_HARM`, `_HELP`, `_kind_of` at lines 95-97 and 339-345 become imports from the new module; every call site keeps working)
- Modify: `backend/app/game/clock_defaults.py` (`_target_ranks` and its callers in `answers`, lines 110-151)
- Modify: `docs/superpowers/specs/2026-11-25-stage3-audit.md` (the controller ruling on target order, lines 68-72 and open item 14: state the new order)
- Test: `backend/tests/test_effect_kind.py` (new), `backend/tests/test_turn_clock_targets.py` (extend)

**Interfaces:**
- Produces: `app.game.effect_kind.HARM: tuple[str, ...]`, `HELP: tuple[str, ...]` (the bot's lists, moved unchanged), `kind_of(text: str) -> str` returning `"harm"`, `"help"` or `""` (the bot's `_kind_of`, moved unchanged), and `target_kind(text: str) -> str`: `kind_of(text)`, except that `"help"` becomes `""` when the lower-cased text contains any of `("lose", "discard", "mill", "exile", "sacrifice", "can't", "destroy", "damage")`.
- Produces in `clock_defaults.py`: `_effect_text(d: Decision, state: GameState) -> str` — the lower-cased rules text of the decision's source (`d.source_id` in `state.cards`, read the way `bot.py` builds `Seen.text`; `""` when there is no source or no text), and `_target_ranks(d, state, pid)` with the same signature and `None` cases as today.

Rank tables (lower is tried first). `_SELF` stays the highest in every table except help:

| kind | others' object | opponent | own object | self |
|---|---|---|---|---|
| `""` (today) | 0 | 2 | 1 | 3 |
| `"harm"` | 0 | 1 | 2 | 3 |
| `"help"` | 2 | 3 | 0 | 1 |

For `"help"` the final guard in `answers` ("every answer names the timed-out player → `[]`") does not apply; for `""` and `"harm"` it stays exactly as it is. `divide` decisions are unchanged.

- [ ] **Step 1: Write the failing unit tests** in `backend/tests/test_effect_kind.py`

```python
from app.game import bot, effect_kind

def test_kind_of_matches_the_bot():
    assert effect_kind.kind_of("destroy target creature") == "harm"
    assert effect_kind.kind_of("target creature gets +3/+3 until end of turn") == "help"
    assert effect_kind.kind_of("draw a card") == ""
    assert bot._kind_of is effect_kind.kind_of

def test_harm_wins_over_help():
    assert effect_kind.kind_of("target creature gets +2/+2. it deals damage equal to its power") == "harm"

def test_mixed_text_is_unknown():
    assert effect_kind.target_kind("target player gains 2 life and discards a card") == ""
    assert effect_kind.target_kind("target player gains 4 life") == "help"
    assert effect_kind.target_kind("exile target creature") == "harm"
```

- [ ] **Step 2: Run them; expect** `ModuleNotFoundError: app.game.effect_kind`.
- [ ] **Step 3: Create `effect_kind.py`** with the Interfaces above and make `bot.py` import `HARM as _HARM, HELP as _HELP, kind_of as _kind_of` from it (delete the bot's own copies).
- [ ] **Step 4: Run** `tests/test_effect_kind.py` and the bot's test files (`grep -l "from app.game import bot\|app.game.bot" tests/*.py`); expect all pass.
- [ ] **Step 5: Write the failing scenario tests** in `backend/tests/test_turn_clock_targets.py`, following that file's existing helpers for a timed-out player with a target decision. Each asserts the option the clock's `answers` puts first, then `replay_matches` and a save/load round trip as the file's other tests do:
  - `test_harm_prefers_an_opponent_over_own_permanent`: source text "~ deals 3 damage to any target"; options: the player's own creature, an opponent (player), the player. First answer names the opponent.
  - `test_harm_prefers_an_opponents_permanent`: same source; options also include an opponent's creature. First answer names that creature.
  - `test_help_prefers_own_permanent`: source text "target creature gets +3/+3 until end of turn" plus a second effect naming a player so the decision offers a player (or a source "target creature or player gains …" as the file's fixtures allow); options: an opponent's creature, the player's own creature. First answer names the own creature.
  - `test_help_may_target_the_player`: source text "target player gains 4 life"; options: both players. First answer names the timed-out player (not `[]`).
  - `test_harm_with_only_own_side_is_left_to_the_table`: harm source; options: the player and the player's own creature only … the own creature is chosen; with the player as the only option the result is `[]`.
  - `test_no_source_text_keeps_todays_order`: a decision with `source_id=None`; the order equals today's (`others' object, own object, opponent, self`).
  - `test_unknown_text_keeps_todays_order`: source text "tap or untap target permanent" → wait: "untap target" is in `HELP`; use "target player draws a card" → today's order.
- [ ] **Step 6: Run them; expect** the harm and help tests to fail on the first-answer assertion, the "today's order" tests to pass.
- [ ] **Step 7: Implement** `_effect_text` and the rank tables in `clock_defaults.py`; the help exemption in the final guard.
- [ ] **Step 8: Run** `tests/test_turn_clock_targets.py tests/test_turn_clock_defaults.py tests/test_turn_clock.py tests/test_turn_clock_driver.py tests/test_rules_playtest_same_target_for_all.py tests/test_rules_wave110a_sower.py tests/test_effect_kind.py`; expect all pass. `ruff check` and `mypy app tools`: no new errors against the base.
- [ ] **Step 9: Update the Stage 3 audit's ruling text** to the three-row table above and say unknown effects keep the old order.
- [ ] **Step 10: Commit** ("Turn clock: target order follows what the effect does (harm at opponents, help at the player's own side)").

### Task 2: Pod stats groups a night's games; notes made true

**Files:**
- Modify: `backend/app/stats/repository.py` (`_result`, line 171) and a new module-level `night_of(game_id: str) -> tuple[str, int]`
- Modify: `frontend/src/pages/podHistory.ts` (new `nights`), `frontend/src/pages/PodStatsPage.tsx` (the "Game history" section, line 162), `frontend/src/pages/podstats.css`, and the `GameResult` type where it is declared
- Modify: `docs/POD_STATS.md`, `docs/CURRENT_STATE.md` (the two "not built" lines: the Ian Malcolm marker is built — `ExileCastablesRow.tsx`, `ZonePile.tsx` badges, `rules/view.py` hints — and Pod stats shows each game's elimination order and now groups a night's games)
- Test: `backend/tests/test_pod_history.py` (extend), `frontend/src/pages/podHistory.test.ts` (extend)

**Interfaces:**
- Produces (backend): `night_of(game_id)` → `(night, game)`: `("room1", 1)` for `"room1"`, `("room1", 3)` for `"room1#3"`; a missing or non-numeric part after `#` gives game `1` and the whole `game_id` as the night. Each result dict gains `"night": str` and `"night_game": int`.
- Produces (frontend): `nights(results: GameResult[]): NightGroup[]` where `NightGroup = { night: string; games: GameResult[]; first: string; last: string }` — `games` ascending by `night_game` then `number`; groups ordered by their most recent `recorded_at`, newest first; `first` / `last` are the earliest and latest `recorded_at`.

- [ ] **Step 1: Write the failing backend tests** in `tests/test_pod_history.py`

```python
def test_night_of_plain_and_numbered_ids():
    assert night_of("room1") == ("room1", 1)
    assert night_of("room1#3") == ("room1", 3)

def test_night_of_odd_game_ids():
    assert night_of("room1#") == ("room1#", 1)
    assert night_of("room1#x") == ("room1#x", 1)

def test_results_carry_their_night(...):  # the file's fixture for recording results
    # record "t1", "t1#2", "t2" → history() entries have night "t1"/1, "t1"/2, "t2"/1
```

- [ ] **Step 2: Run; expect** `ImportError: night_of`.
- [ ] **Step 3: Implement** `night_of` and the two fields in `_result`.
- [ ] **Step 4: Run** `tests/test_pod_history.py tests/test_pod_stats.py`; expect pass.
- [ ] **Step 5: Write the failing frontend tests** in `podHistory.test.ts`: `groups games of one night in play order` (three results, two with night "t1" games 2 and 1 → one group `[1, 2]`, one group for "t2", newest group first); `groups a night that spans days and has a gap` (night "t1" games 1 and 3 recorded on different dates → one group, `first` and `last` differ, games `[1, 3]`); `a result without night fields is a night of its own` (older client data: `night` undefined → grouped by `game_id`).
- [ ] **Step 6: Run** `npx vitest run src/pages/podHistory.test.ts`; expect fail (`nights` not exported).
- [ ] **Step 7: Implement `nights`**, then render the history by night in `PodStatsPage.tsx`: a night with one game renders exactly as today; a night with two or more gets a heading above its games — `Game night · <date>` (or `<first date> – <last date>` when they differ) `· N games` and one line `Winners: <game 1 winner>, <game 2 winner>, …` (a game with no winner shows "no result" / "draw" as the entry does). The heading is an `h3`; the games' own headings become `h4` inside a night group. Opening a game from a player's sheet (`onOpenGame`) still scrolls to it.
- [ ] **Step 8: Run** `npm run typecheck` and `npm test`; expect pass.
- [ ] **Step 9: Update the docs** listed above.
- [ ] **Step 10: Commit** ("Pod stats: a night's games are grouped; notes corrected for the exile marker and elimination order").
