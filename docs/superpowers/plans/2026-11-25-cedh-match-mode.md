# cEDH Match Mode Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A host-chosen, server-enforced "cEDH match" for a LAN Commander table: d20 picks the first player, the Commander London mulligan, no take-backs of any kind, and a turn clock that can't be switched off while a game runs, shown to everyone by a "cEDH" badge.

**Architecture:** One flag, `LobbySettings.cedh` in the lobby and `GameSettings.cedh` in the game (saved with the table, `False` for old saves). A small module `app/game/cedh.py` holds the messages and the two pure checks (take-backs, clock settings). Every door back is refused at its single choke point: `undo_rights` and the three `GameSession` history methods, `undo_requests`, the `restore_state` and `configure` / `restart_game` handlers, and the save, snapshot, load and backup routes. One ordering function in `multiplayer/night.py` serves both the start and the rematch. The UI only reads `settings.cedh` and explains the locks.

**Tech Stack:** Python 3.12, FastAPI, pydantic, pytest (`backend/`); TypeScript, React, Vite, Vitest (`frontend/`). No new dependency.

**Spec:** `docs/superpowers/specs/2026-11-25-cedh-match-mode-design.md` (approved 2026-11-25). Every "decided" bullet and every owner answer is a requirement, and every "my call" bullet is followed as written. The review-gate points come from `docs/superpowers/specs/2026-11-21-internet-play-design.md` "Review gate (every stage)".

**Base:** branch `cedh-match-mode` from GitHub `main` at `a31411bf` (Stages 1–3 merged, including Stage 3's final fix wave: clock_defaults target ordering, per-game reconnect-grace budget). Worktree `C:\Users\littl\Desktop\FyodorSource\Fyodor-cedh`. Read `api/turn_clock.py` and `game/turn_clock.py` as they are: this plan names their stable parts only.

## Global Constraints

- Turn order: "every seated player rolls a d20 on the server; the highest roll goes first (ties re-roll among the tied players only); the others follow the seats clockwise from that player (seating is not reshuffled)". Reuse `roll_order`. The pod rule's "winner goes last" and `Night.plan` never apply to a cEDH game.
- Mulligan: "the existing `commander_london` preset". Undo: "undo and redo are refused for everyone, the host included, and undo *requests* to the table are refused too."
- Exact messages: `"No take-backs: this is a cEDH match."` and `"The turn clock is part of this cEDH match."`. Badge title: `"cEDH match: d20 turn order, Commander London mulligan, no take-backs, turn clock on"`.
- Clock defaults (Stage 3's): bank 25 minutes (1500 s), buffer 30 seconds, at zero "Act for the player". Values can be changed in the lobby before the start and are locked once it starts. **Add time** and **Give more time to reconnect** keep working.
- "Crash recovery is kept" (it restores the latest state). "the autosave/crash record stays". Hand saves are refused.
- The lock "holds only while a game runs". "Between games the host may switch cEDH off". A rematch keeps `cedh`: "a new d20 roll, fresh clock banks".
- Offered only for "a started LAN table, Commander format, not Sandbox, not a practice table, not hot-seat". Lobbies are LAN-only and practice tables never have one, so the code checks `format == "commander"`.
- Project policy (`.claude/skills/fyodor-game-development/SKILL.md`): the server is authoritative; hidden information never leaks; "new state has defaults so old saves load (`cedh: false`)"; every behaviour has a scenario test, `replay_matches` and a save/load round trip.
- "One host check (`room_host` / `authorize`); strict payloads; no new broad except." Every refusal is an `ActionError` or `HTTPException` (409), or a 422 for bad input.
- Commands, from `backend/`: `.venv/Scripts/ruff check . && .venv/Scripts/mypy app tools`, plus the task's own test files with `.venv/Scripts/python -m pytest <files> -q`. Do **not** run the full suite: the controller runs it. From `frontend/`: `npm run typecheck && npm test`.
- UI follows `.claude/skills/fyodor-ui-design/SKILL.md`: icon and text (never colour alone), visible focus, a reason line on every locked control, and the existing `locked-field` / `shared-chip` patterns. No new glyph or dependency.

## Review Focus

1. **The host turns rules automation Off (or starts with it Off), and the "required" clock silently charges nobody** (`waiting_on` returns `{}` while automation is off). Expected: a cEDH game can't start at Off, and can't be switched to Off mid-game. Pause stays available as the engine-bug escape hatch. (Task 1 `test_cedh_needs_automation_to_start`, Task 3 `test_configure_refuses_automation_off`)
2. **Fyodor restarts mid-cEDH game, then the pod goes back to the lobby.** Expected: the table comes back as cEDH with the locks and the clock, recovery itself is not refused, and the lobby rebuilt after the restart still has cEDH on. (Task 4 `test_crash_recovery_keeps_a_cedh_table_locked`, Task 2 `test_lobby_after_a_restart_keeps_cedh`)
3. **Ctrl+Z, the post-action "Undo" toast, or "Ask to undo" at a cEDH table.** Expected: no request is sent, the button says why, and the server answer is the same if one is sent anyway. (Task 3 `test_view_never_offers_to_ask`, Task 7 `undoPolicy.test.ts` cEDH cases)
4. **The host switches cEDH off between games.** Expected: the next game is casual (undo works, the pod rule or the chosen order applies), and the mulligan and clock are left as they were. (Task 2 `test_cedh_off_between_games_starts_casual`)
5. **A three-way tie on the top roll at the start.** Expected: only the tied players re-roll, the seating is unchanged, the first player is the tie-break winner, and every round is public in `night.rolls`. (Task 2 `test_start_ties_reroll_and_seating_is_kept`)

## Resolved ambiguities (the executor follows these; the owner may overrule)

- **Host "Restart game"** (`restart_game` with `first is None and not fresh`) resets every deck to turn 1, a whole-game do-over. It is refused under cEDH with the no-take-backs message. Karn Liberated's 727 restart (`first` set by the engine) and the test-table `fresh` restart stay.
- **Automation.** A cEDH game needs Assisted or Full: a start blocker line, and a hard 409 at the start that **Start anyway** can't skip. Mid-game, `configure automation="off"` is refused. Pause and Assisted/Full switches stay.
- **Turn-order select:** shown locked ("d20: highest goes first") with a reason line, not hidden. The stored `turn_order` is kept for when cEDH is switched off.
- **First player chosen by the host:** `StartIn.first_player` as an int at a cEDH lobby is refused (409 `"A cEDH match's first player is decided by d20."`).
- **Lobby pinning:** a `LobbySettings` validator pins `mulligan_rule="commander_london"`, `mulligan_policy=None` and `clock.on=True` while cEDH is on (like Sandbox pins automation). Switching cEDH off leaves them as they are.
- **Snapshots:** taking one is refused under cEDH (as the hand save is: it is only a point to go back to). Listing snapshots and reading the history stay.
- **Loads (owner, 2026-11-26: block older autosaves):** `/saves/{id}/load` is refused (409 `NO_TAKE_BACKS`) for **any save whose state is cEDH** (`settings.cedh`), whether or not a table is running, and also over a running cEDH table. Closing a cEDH table and loading one of its older autosaves is therefore refused: there is no way back. Only crash recovery brings a cEDH table back, and it uses the latest state (it calls `saves.load` directly, not the route). `/packages/import` only adds a save, so it needs no refusal (loading it is then refused by the route).
- **Backups:** both restore routes are refused while any running cEDH table exists, because a staged restore brings back the backup's live-table journal, which is an earlier state.
- **Lobby preview:** a new preview source `"d20_first"`. The order shown is the seating, and the first player is unknown until the roll. Today's d20 note ("The rolls set the seating") is false for cEDH.
- **Save/load round trip** (the hand save and the load route are refused): `services.saves.save(...)`, then `services.saves.load(id)` directly (the path crash recovery uses). Also the `GameState` dump/validate round trip.
- **Badge icon:** the existing `crown` (`swords` already marks the combat filter in the same bar).

## File map

| File | Responsibility |
|---|---|
| `backend/app/game/cedh.py` (new) | Messages, `take_back_refusal`, `clock_refusal` |
| `backend/app/game/state.py`, `multiplayer/lobby.py` | `GameSettings.cedh`, `LobbySettings.cedh` and its validator |
| `backend/app/multiplayer/night.py`, `multiplayer/hub.py` | `cedh_first`, `Night.preview(cedh=)`, `Room.cedh_running`, start blocker |
| `backend/app/api/games.py`, `api/night.py` | Lobby settings, start, save, snapshot, load; rematch, `_settings_of` |
| `backend/app/game/undo_rights.py`, `undo_requests.py`, `session.py` | No undo, redo, undo-to or request |
| `backend/app/game/handlers/players.py`, `objects.py`, `solo.py` | Refuse `restore_state`; lock `configure`; refuse the host's `restart_game` |
| `backend/app/api/turn_clock.py`, `api/backups.py` | Clock lock; backup restore refusal |
| `frontend/src/game/cedh.ts`, `game/CedhChip.tsx`, `pages/CedhSetting.tsx` (new) | Copy, the badge, the lobby toggle |
| `frontend/src/pages/LobbyScreen.tsx`, `pages/seating.ts`, `game/TopBar.tsx`, `game/undoPolicy.ts`, `game/HistoryDialog.tsx`, `game/HostTools.tsx`, `game/TurnClockHostSection.tsx`, `types/game.ts`, `pages/lobby.css` | Badge placement, locks, reasons |

---

### Task 1: The flag, the lobby toggle and its locks

**Files:**
- Create: `backend/app/game/cedh.py`, `backend/tests/test_cedh_lobby.py`
- Modify: `backend/app/game/state.py` (`GameSettings`), `backend/app/multiplayer/lobby.py` (`LobbySettings`), `backend/app/multiplayer/night.py` (`Night.preview`), `backend/app/multiplayer/hub.py` (`lobby_view`, `start_blockers`, `Room`), `backend/app/api/games.py` (`CreateGameIn`, `_create_lobby`, `LobbySettingsIn`, `lobby_settings`)

**Interfaces:**
- Produces (in `app/game/cedh.py`):
  - `NO_TAKE_BACKS = "No take-backs: this is a cEDH match."`, `CLOCK_LOCKED = "The turn clock is part of this cEDH match."`, `NEEDS_AUTOMATION = "A cEDH match needs rules automation (Assisted or Full): the turn clock runs only with it."`, `D20_ONLY = "A cEDH match's first player is decided by d20."`, `SUMMARY = "cEDH match: d20 turn order, Commander London mulligan, no take-backs, turn clock on"`, `NOTICE = "This is a cEDH match: d20 turn order, Commander London mulligan, no take-backs, turn clock on."`, `ORDER_NOTICE = "Turn order: everyone rolled a d20. The highest goes first, then around the table as seated."`.
  - `LOCKED_CLOCK_FIELDS = ("on", "bank_seconds", "buffer_seconds", "at_zero")`.
  - `take_back_refusal(state: GameState) -> str | None` returns `NO_TAKE_BACKS` when `state.settings.cedh`.
  - `clock_refusal(state: GameState, old: ClockSettings | None, new: ClockSettings) -> str | None` returns `CLOCK_LOCKED` when cEDH and (`not new.on`, or `old` is set and any `LOCKED_CLOCK_FIELDS` value differs); otherwise None. It is consumed in Task 5.
- Produces: `GameSettings.cedh: bool = False`; `LobbySettings.cedh: bool = False`; `CreateGameIn.cedh: bool = False` (passed into `LobbySettings` by `_create_lobby`); `LobbySettingsIn.cedh: bool | None = None`.
- Produces: `Night.preview(seats, winner, mode, *, cedh: bool = False) -> dict`. With `cedh` it returns `{"source": "d20_first", "order": list(seats), "previous_winner": None}`. `lobby_view` passes `settings.cedh`.
- Produces: `Room.cedh_running` (property): `self.started and self.game is not None and self.game.state.settings.cedh`.

- [ ] **Step 1: Branch** already made: `cedh-match-mode` in `Fyodor-cedh` from `main` at `a31411bf`. Check `git log` shows the spec/plan commit on top of it.
- [ ] **Step 2: Write the failing tests** in `test_cedh_lobby.py`, using `create_lobby` and `h` from `tests.test_lobby`:
  - `test_turning_cedh_on_pins_the_mulligan_and_the_clock`: a lobby with `mulligan_rule="boston_custom"` and the clock off. POST settings `{"cedh": true}` gives 200, and then `lobby.mulligan_rule == "commander_london"`, `lobby.mulligan_policy is None`, `lobby.clock.on is True`, `lobby.clock.bank_seconds == 1500`, `buffer_seconds == 30` and `at_zero == "act"`. Every seat's `ready` is False.
  - `test_pinned_while_on_and_free_after`: with cEDH on, POST `{"mulligan_rule": "london", "clock": {"on": false}}` still leaves `commander_london` and `clock.on`. After POST `{"cedh": false}`, the same patch applies. Don't assert the other clock values here: a clock patch replaces the whole object.
  - `test_cedh_clock_values_can_change_before_the_start`: POST `{"clock": {"on": true, "bank_seconds": 1200, "buffer_seconds": 20, "at_zero": "show"}}` with cEDH on is stored as sent.
  - `test_a_sandbox_lobby_is_never_cedh`: `create_lobby(client, format="sandbox", cedh=True)` gives `lobby.cedh is False`, and so does switching an existing cEDH lobby to Sandbox.
  - `test_only_the_host_sets_cedh`: Bob's POST `{"cedh": true}` gives 403.
  - `test_the_lobby_view_and_preview_say_cedh`: the view's `settings["cedh"] is True` for the host, for Bob and for a spectator. With two players seated, `turn_preview == {"source": "d20_first", "order": ["p1", "p2"], "previous_winner": None}`.
  - `test_cedh_needs_automation_to_start` (Review Focus 1): with automation `"off"`, `NEEDS_AUTOMATION` is in `start_blockers`; with `"full"` it is not.
  - `test_old_records_load_casual`: `GameSettings.model_validate({}).cedh is False`, and `LobbySettings.model_validate({}).cedh is False`.
  - `test_take_back_and_clock_refusals`: unit cases for `take_back_refusal` and `clock_refusal`: off is refused; a bank, buffer or at-zero change is refused; a `grace_seconds`-only change is None; a casual table is always None.
- [ ] **Step 3: Run** `.venv/Scripts/python -m pytest tests/test_cedh_lobby.py -q`. Expected: FAIL (no `cedh` field, no module).
- [ ] **Step 4: Implement.**
  - `LobbySettings`: extend the `_sandbox_starts_manual` validator. Sandbox sets `cedh = False` before the cEDH branch. cEDH pins the three fields.
  - `lobby_settings`: add `"cedh"` to the Ready-reset tuple.
  - `start_blockers`: append `NEEDS_AUTOMATION` when `settings.cedh and settings.automation == "off"`.
- [ ] **Step 5: Run** the test file. Expected: PASS. Then run `tests/test_lobby.py tests/test_turn_clock_settings.py -q`. Expected: PASS (casual lobbies are unchanged).
- [ ] **Step 6: Commit** `cEDH match: the lobby flag, its pinned mulligan and clock, the start blocker`.

### Task 2: Turn order by d20 at the start and the rematch; between games

**Files:**
- Create: `backend/tests/test_cedh_start.py`
- Modify: `backend/app/multiplayer/night.py`, `backend/app/api/games.py` (`start_game`), `backend/app/api/night.py` (`rematch`, `_settings_of`)

**Interfaces:**
- Consumes: Task 1's flag and messages.
- Produces: `cedh_first(seats: list[str], roll: Callable[[], int] | None = None) -> tuple[str, list[dict[str, int]]]` in `night.py`. It returns the first seat and every d20 round: `roll_order(seats, roll or d20)`, where `d20` is looked up **at call time** so tests can `monkeypatch.setattr("app.multiplayer.night.d20", …)`. `start_game` and `rematch` both call it, and nothing else orders a cEDH game.
- Produces (test helper): `cedh_table(client, monkeypatch=None, rolls: list[int] | None = None, *, players: int = 2) -> tuple[str, str, list[str]]` gives `(gid, host_token, all_seat_tokens)`. It creates the lobby (`automation="full"`, `cedh=True`), seats Alice, Bob (and Cat), and starts with `first_player: "random"`. Tasks 3–5 import it.

- [ ] **Step 1: Write the failing tests** (rolls are scripted through the monkeypatched `night.d20`):
  - `test_start_rolls_and_keeps_the_seating`: 3 players, rolls `[5, 17, 9]`. The game's `seat_order` is `["p1", "p2", "p3"]` (names Alice, Bob, Cat in that order), `turn.active_player == "p2"`, and `night.order_source == "d20"`. The view's `night.rolls == [{"p1": 5, "p2": 17, "p3": 9}]`. Notices include `cedh.NOTICE` and `cedh.ORDER_NOTICE`. `state.settings.cedh is True`, `state.settings.mulligan.id == "commander_london"` and `room.game.clock.settings.on is True`.
  - `test_start_ties_reroll_and_seating_is_kept` (Review Focus 5): 3 players, rolls `[12, 12, 12, 3, 8, 1]`. The seating is unchanged, the first player is `p2`, and there are two rounds, the second over all three.
  - `test_cedh_ignores_the_pod_rule_and_a_chosen_first_player`: a lobby with `turn_order="pod"` still keeps the seating. `first_player: 1` gives 409 `D20_ONLY`.
  - `test_cedh_start_refuses_automation_off_even_forced`: `force: true` with automation off gives 409 `NEEDS_AUTOMATION`.
  - `test_rematch_rolls_again_with_fresh_banks`: record a single-winner result for `p1`, then `night_api.rematch`. The new game rolled again (scripted), with no `winner_last`: `previous_winner is None`, the seat order is the old one minus any player who left, and the new first player is the roll's winner. The clock is a new `TurnClock` with the same settings and full banks, and `settings.cedh` stays True.
  - `test_cedh_off_between_games_starts_casual` (Review Focus 4): `to_lobby`, then the host POSTs `{"cedh": false}` (200), then start. `settings.cedh is False`, an undo is accepted, and the mulligan is still `commander_london`.
  - `test_lobby_after_a_restart_keeps_cedh` (Review Focus 2): set `room.lobby = None` (as after a restart), then `to_lobby`. `room.lobby.cedh is True`.
  - `test_cedh_game_round_trips`: `replay_matches(room.session)`; the `GameState` dump/validate round trip; and `services.saves.save(state, history, name="x")`, then `services.saves.load(id)` directly (the crash-recovery path; the route is refused in Task 4), after which the loaded `settings.cedh is True`.
- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_cedh_start.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement.**
  - `start_game`, when `lobby.cedh` (the Sandbox validator already cleared it):
    - Refuse `NEEDS_AUTOMATION` before the `force` check, and an int `first_player` with `D20_ONLY`.
    - Skip the `pod_rule` branch. Set `first_seat, night.rolls = cedh_first(order)`, `night.order_source = "d20"`, `night.previous_winner = None`, and `first = order.index(first_seat)`.
    - Build `GameSettings(..., cedh=True)` and post the two notices (in place of the generic d20 notice).
    - The rolls are keyed by lobby seat before `hub.start`, which remaps them.
  - `rematch`, when `old.settings.cedh`:
    - `seats` as today, then `first_seat, rolls = cedh_first(seats)`, and `new_game([setups for seats], first_player=seats.index(first_seat))`.
    - The clock is `TurnClock(settings=<old clock settings or ClockSettings()>.model_copy(update={"on": True}))`.
    - Use the same two notices, and pass `seats` to `hub.start`.
  - `_settings_of`: pass `cedh=s.cedh`.
- [ ] **Step 4: Run** the file, then `tests/test_game_night.py tests/test_game_night_postgame.py tests/test_turn_clock_saves.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `cEDH match: d20 picks the first player at the start and every rematch; seating kept`.

### Task 3: No take-backs (undo, redo, undo-to, requests, the undo setting, restart)

**Files:**
- Create: `backend/tests/test_cedh_take_backs.py`
- Modify: `backend/app/game/undo_rights.py`, `backend/app/game/session.py` (`undo`, `undo_to`, `redo`), `backend/app/game/undo_requests.py` (`request`, `ask`), `backend/app/game/handlers/objects.py` (`configure`), `backend/app/game/handlers/solo.py` (`restart_game`)

**Interfaces:**
- Consumes: `cedh.take_back_refusal`, `cedh.NO_TAKE_BACKS`, and `cedh_table` from Task 2.
- Produces: `undo_rights.refusal(...)` returns `NO_TAKE_BACKS` first when cEDH (any op, any actor, `host=True` included). `undo_rights.check_take_backs(state: GameState) -> None` raises `ActionError(NO_TAKE_BACKS)`. It is called at the top of `GameSession.undo` (before the `approved` branch), `undo_to` and `redo`. `undo_requests.ask` returns None under cEDH, and `request` raises `NO_TAKE_BACKS` before any other check.

- [ ] **Step 1: Write the failing tests** (after one accepted action, e.g. `{"type": "life", "player": "p1", "delta": -1}`, so there is something to undo):
  - `test_undo_and_redo_are_refused_for_everyone`: HTTP `/undo` from Bob and from the host gives 409 `NO_TAKE_BACKS`. `/redo` from the host gives the same (set up the redo with `room.session.state, _ = room.session.history.undo()`, the `replay_journal` idiom, so state and history stay together).
  - `test_socket_undo_is_refused`: the WebSocket `undo` message (as `tests.conftest.connect_game` sends it) is answered with the same error, and the state is unchanged.
  - `test_undo_back_to_here_is_refused`: `/history/0/undo` from the host gives 409 `NO_TAKE_BACKS`, and so does a direct `room.session.undo_to("p1", 0, host=True)` (the path `/test/take-back` uses). `history.cursor` is unchanged.
  - `test_requests_are_refused`: `/undo-request` `{"op": "request"}` gives 409 `NO_TAKE_BACKS`, and `undo_request` stays None.
  - `test_view_never_offers_to_ask` (Review Focus 3): every seat's view has `undo_ask is None` and `settings.cedh is True`.
  - `test_configure_locks_the_undo_setting`: `{"type": "configure", "undo_policy": "host"}` from the host gives 409 `NO_TAKE_BACKS`. `{"type": "configure", "auto_untap": false}` is accepted.
  - `test_configure_refuses_automation_off` (Review Focus 1): `automation: "off"` gives 409 `NEEDS_AUTOMATION`. `automation_paused: true` and `automation: "assisted"` are accepted.
  - `test_host_restart_is_refused`: `{"type": "restart_game", "draw": 7}` from the host gives 409 `NO_TAKE_BACKS`.
  - `test_casual_tables_are_unchanged`: the same undo, request and configure calls on a non-cEDH LAN table behave as before (200 or the old messages).
  - Each accepted-path test ends with `replay_matches(room.session)`.
- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_cedh_take_backs.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the Interfaces above.
  - `configure`: raise `NO_TAKE_BACKS` when cEDH and `a.undo_policy is not None and a.undo_policy != settings.undo_policy`. Raise `NEEDS_AUTOMATION` when cEDH and `a.automation == "off"`. Both are checked before anything changes.
  - `restart_game`: raise `NO_TAKE_BACKS` when cEDH and `a.first is None and not a.fresh` (727 and the test-table restart stay).
- [ ] **Step 4: Run** the file, then `tests/test_undo_policy.py tests/test_undo_requests.py tests/test_undo_to.py tests/test_out_of_game_actions.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `cEDH match: no undo, redo, undo request or restart, for anyone`.

### Task 4: No way back (restores, saves, snapshots, loads, backups); recovery kept

**Files:**
- Create: `backend/tests/test_cedh_restores.py`
- Modify: `backend/app/game/handlers/players.py` (`restore_state`), `backend/app/api/games.py` (`save_game`, `take_snapshot`, `load_save`), `backend/app/api/backups.py` (`restore_listed`, `restore_upload`)

**Interfaces:**
- Consumes: `cedh.take_back_refusal`, `Room.cedh_running`, `cedh_table`.
- Produces: `restore_state` raises `ActionError(NO_TAKE_BACKS)` when the **current** state is cEDH. This one check covers snapshot restore, history restore and any other `RestoreState`.
- Produces: `save_game` and `take_snapshot` raise 409 `NO_TAKE_BACKS` when `room.cedh_running`. `load_save` raises 409 `NO_TAKE_BACKS` when the save's own state is cEDH (`settings.cedh`), or when `existing is not None and existing.cedh_running`, before it closes anything.
- Produces: `backups.cedh_block(services: Services) -> None` raises 409 `f"{NO_TAKE_BACKS} Finish or close “{name}” before restoring a backup."` for the first running cEDH room in `services.hub.rooms`. Both restore routes call it before staging.

- [ ] **Step 1: Write the failing tests:**
  - `test_snapshot_and_history_restores_are_refused`: put a snapshot dict straight into `room.session.table_snapshots` (the take route is refused). The host's `/snapshots/{id}/restore` and `/history/1/restore` both give 409 `NO_TAKE_BACKS`, and `state.seq` is unchanged.
  - `test_hand_save_and_snapshot_are_refused`: `/save` and `POST /snapshots` from the host give 409 `NO_TAKE_BACKS`. `services.saves.list_all()` holds only autosaves of this game.
  - `test_loading_over_a_running_cedh_table_is_refused`: `services.saves.save(...)` of the table, then `/saves/{id}/load` gives 409 `NO_TAKE_BACKS`, and the room is still there with the same `revision`. A casual save loaded over a running cEDH table is refused the same way.
  - `test_an_older_cedh_autosave_cannot_be_loaded_after_closing` (owner: no way back): play two actions so autosaves exist, `services.hub.close(gid)`, then `/saves/{id}/load` of each cEDH autosave (and of an imported cEDH package) gives 409 `NO_TAKE_BACKS`. A casual save still loads (201).
  - `test_backup_restores_are_refused_while_a_cedh_table_runs`: `/backups/restore` (body irrelevant) and `/backups/{name}/restore` for a backup made with `POST /backups` give 409 starting with `NO_TAKE_BACKS`. After the table is closed, the listed restore is accepted (200).
  - `test_crash_recovery_keeps_a_cedh_table_locked` (Review Focus 2): the `test_turn_clock_saves.test_a_host_clock_change_survives_a_crash` pattern (`create_app(settings)`, `claim_host`, `cedh_table`, `crash`, a second `TestClient`). The table is back with `settings.cedh is True` and the clock on, `/undo` gives 409 `NO_TAKE_BACKS`, and the autosave record exists.
  - `test_a_casual_table_still_restores_and_saves`: the same routes on a non-cEDH table give 200/201.
- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_cedh_restores.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the Interfaces above. `services.autosave` and `recover_rooms` stay untouched (they call `saves.save` and `saves.load` directly).
- [ ] **Step 4: Run** the file, then `tests/test_recovery.py tests/test_turn_clock_saves.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `cEDH match: no restore, hand save, snapshot, load or backup restore over a running match; recovery kept`.

### Task 5: The locked clock

**Files:**
- Create: `backend/tests/test_cedh_clock.py`
- Modify: `backend/app/api/turn_clock.py` (`change_clock`)

**Interfaces:**
- Consumes: `cedh.clock_refusal` from Task 1, and `cedh_table`.
- Produces: in `change_clock`'s `op == "settings"` branch, inside `room.lock` and before the clock is touched: `if (why := clock_refusal(session.state, old.settings if old else None, body.settings)) is not None: raise HTTPException(409, why)`. The `add_time` and `grace` ops are unchanged.

- [ ] **Step 1: Write the failing tests:**
  - `test_the_host_cannot_turn_a_cedh_clock_off_or_change_it`: `{"op": "settings", "settings": {"on": false}}`, a bank change, a buffer change and an `at_zero` change each give 409 `CLOCK_LOCKED`. The settings and the notices are unchanged.
  - `test_reconnect_grace_add_time_and_grace_still_work`: a settings body equal to the current one except `grace_seconds` gives 200. `add_time` 300 for `p2` gives 200 and a bank of 1800. `grace` for an away `p2` gives 200 (make `p2` away with the presence pattern in `tests/test_turn_clock_driver.py`).
  - `test_a_casual_clock_still_turns_off`: a non-cEDH table's `{"on": false}` gives 200.
- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_cedh_clock.py -q`. Expected: FAIL.
- [ ] **Step 3: Implement** the Interfaces line.
- [ ] **Step 4: Run** the file, then `tests/test_turn_clock_settings.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `cEDH match: the turn clock can't be switched off or changed mid-game; add time and grace stay`.

### Task 6: The badge and the lobby

**Files:**
- Create: `frontend/src/game/cedh.ts`, `frontend/src/game/CedhChip.tsx`, `frontend/src/game/CedhChip.test.ts`, `frontend/src/pages/CedhSetting.tsx`, `frontend/src/pages/CedhSetting.test.ts`
- Modify: `frontend/src/types/game.ts` (`LobbySettings.cedh?: boolean`, `game.settings.cedh?: boolean`, and `"d20_first"` in the `turn_preview.source` union), `frontend/src/pages/seating.ts` (`previewParts`), `frontend/src/pages/seating.test.ts`, `frontend/src/pages/LobbyScreen.tsx` (header, `NextGame`, `SettingsDialog`), `frontend/src/pages/lobby.css`

**Interfaces:**
- Produces (`game/cedh.ts`): `CEDH_TITLE`, `NO_TAKE_BACKS` and `CLOCK_LOCKED` (the server's strings, verbatim), `CEDH_LOCK = "Part of the cEDH match."`.
- Produces: `CedhChip()` renders `<span className="cedh-chip" tabIndex={0} title={CEDH_TITLE} aria-label={CEDH_TITLE}>`, containing `<Icon name="crown" />` and the text `cEDH`. It is styled beside `.shared-chip` (the same height in the lobby; focus-visible outline).
- Produces: `CedhSetting({ value, onChange }: { value: boolean; onChange: (v: Pick<LobbySettings, "cedh">) => void })`. It is a checkbox "cEDH match" with `data-testid="lobby-cedh"`, plus the hint "d20 picks the first player, Commander London mulligan, no take-backs (no undo, redo, restore or hand save), turn clock on. Locked once the game starts; you can switch it off between games."
- Produces: `previewParts` for `source === "d20_first"` returns `{ order, first: null, note: "Everyone rolls a d20 at the start: highest goes first, then around the table as seated. Ties reroll.", source }`. `MiniTable` draws its die for `"d20"` and `"d20_first"`.

- [ ] **Step 1: Write the failing Vitest cases:**
  - `CedhChip.test.ts`: the markup contains `cEDH`, `tabindex="0"` and the exact `CEDH_TITLE`.
  - `CedhSetting.test.ts`: checked and unchecked markup, and the hint text.
  - `seating.test.ts`: a `"d20_first"` preview keeps the seating order, has `first: null`, and its note does not contain "set the seating".
- [ ] **Step 2: Run** `npm test -- CedhChip CedhSetting seating`. Expected: FAIL.
- [ ] **Step 3: Implement** the files above. In `LobbyScreen`:
  - `lobby-door` shows `<CedhChip />` when `s.cedh`.
  - `NextGame`: for the host under cEDH, the "First player" segments become a `locked-value` "d20 (cEDH match)" with the lock icon. `house-rules` gains `<div><dt>Match</dt><dd>cEDH</dd></div>`.
  - `SettingsDialog`:
    - `<CedhSetting>` goes after the Format fieldset and is hidden for Sandbox. Turning it on in the draft also sets `mulligan_rule: "commander_london"` and `clockPatch(draft.clock, { on: true })`.
    - While `draft.cedh`, the Mulligan and Turn order fields are `locked-field`s ("Commander London" / "d20: highest goes first"), with `CEDH_LOCK` as the reason.
    - `TurnClockSetting` gets a new optional prop `locked?: boolean` that disables only its On checkbox and appends `CEDH_LOCK` to its hint.
- [ ] **Step 4: Build it with `frontend-design`** per `fyodor-ui-design`: run the app, then screenshot the lobby with cEDH on, as the host and as a guest, at 1920×1080 and a laptop size. Run `impeccable critique` on the chip and the locked fields, and fix the concrete findings.
- [ ] **Step 5: Run** `npm run typecheck && npm test` in `frontend/`. Expected: PASS.
- [ ] **Step 6: Commit** `cEDH match: the badge, the lobby toggle and its locked settings`.

### Task 7: The table: badge, and every take-back control explained

**Files:**
- Modify: `frontend/src/game/undoPolicy.ts`, `frontend/src/game/undoPolicy.test.ts`, `frontend/src/game/TopBar.tsx`, `frontend/src/game/HistoryDialog.tsx`, `frontend/src/game/HostTools.tsx` (`UndoSetting`), `frontend/src/game/TurnClockHostSection.tsx`, `frontend/src/game/TurnClockHostSection.test.ts`

**Interfaces:**
- Consumes: `CedhChip`, `NO_TAKE_BACKS`, `CLOCK_LOCKED` from Task 6.
- Produces: `undoRefusal` returns `NO_TAKE_BACKS` when `view.game.settings.cedh`, right after the spectator line. `undoMode` checks `undoRefusal` **before** `g.undo_ask` when cEDH, so it yields `{ kind: "refused", why: NO_TAKE_BACKS }`.
- Produces: `ClockSettingsRow({ s, busy, cedh, change })`, exported from `TurnClockHostSection.tsx` (today's settings row, moved out). Under `cedh`, On, At zero and Grace per decision are disabled and the row shows `CLOCK_LOCKED`. Reconnect grace and the per-player `ClockRow` buttons stay enabled.

- [ ] **Step 1: Write the failing Vitest cases:**
  - `undoPolicy.test.ts` (Review Focus 3): under `settings.cedh` with `can_undo`, `undo_ask` set and the host viewer, `undoMode` is `refused` with `NO_TAKE_BACKS`, and `undoRefusal(…, "redo")` is `NO_TAKE_BACKS`. A spectator still reads "Spectators can't undo.".
  - `TurnClockHostSection.test.ts`: under `cedh: true`, the `ClockSettingsRow` markup has exactly 3 `disabled=""` controls and contains `CLOCK_LOCKED`. Under `cedh: false` it has none.
- [ ] **Step 2: Run** `npm test -- undoPolicy TurnClockHostSection`. Expected: FAIL.
- [ ] **Step 3: Implement:**
  - `TopBar` shows `<CedhChip />` beside `SharedChip` when `view.game.settings.cedh`, for every viewer. Under cEDH, `tableMenu` "Save game…" and `soloMenu` "Restart game…" get `disabled: true, hint: "no take-backs (cEDH)"`.
  - `HistoryDialog` under cEDH hides "Save snapshot", "Restore" and "Restore from here", and shows the hint `NO_TAKE_BACKS` (reading the history stays).
  - `UndoSetting`'s select is disabled under cEDH, with `NO_TAKE_BACKS` as its hint.
- [ ] **Step 4: Verify in the app:** a two-seat cEDH LAN table, screenshots of the top bar (host, guest and spectator), the More menu, Snapshots & history, and Host tools. Ctrl+Z sends no request (the network tab is empty). Run `impeccable critique` on the top bar and fix the concrete findings.
- [ ] **Step 5: Run** `npm run typecheck && npm test`. Expected: PASS.
- [ ] **Step 6: Commit** `cEDH match: the table badge; undo, saves, restores and clock controls say why they are locked`.

### Task 8: Review gate

**Files:**
- Create: `docs/superpowers/specs/2026-11-25-cedh-audit.md`
- Modify: `docs/LAN_PLAY.md` (a "cEDH match" section after "Turn clock"), `docs/CURRENT_STATE.md` (one batch entry at the top, as for Stage 3)

- [ ] **Step 1:** From `backend/`, run `.venv/Scripts/ruff check . && .venv/Scripts/mypy app tools` and `.venv/Scripts/python -m pytest tests/test_cedh_lobby.py tests/test_cedh_start.py tests/test_cedh_take_backs.py tests/test_cedh_restores.py tests/test_cedh_clock.py -q`. From `frontend/`, run `npm run typecheck && npm test`. Paste the summaries into the audit file. (The full pytest suite and the independent reviews are the controller's.)
- [ ] **Step 2:** In the audit file, list every route that puts an earlier state on a table, or that could. Give each its refusal and its test:
  - `/undo`, `/redo`, the WS undo/redo, `/history/{n}/undo`, `/test/take-back`, `/undo-request`
  - `/snapshots/{id}/restore`, `/history/{n}/restore` (via `restore_state`), `POST /snapshots`, `/save`
  - `/saves/{id}/load`, both `/backups…/restore` routes, the host's `restart_game`
  - Not refused, with the reason: crash recovery (latest state), autosave, `/packages/import` (adds a save only; loading it is refused).
  - Refused by the owner's decision: close-then-load-an-older-autosave (`/saves/{id}/load` of any cEDH save).
  - Residual, for the owner: restoring a whole backup while no cEDH table runs can bring back a cEDH table from the backup's journal (an earlier state); backup restore is an install-wide admin action. Say whether this is reachable and how.
  - Accepted, per the spec's Risks: manual table tools (`load-deck`, `reset_deck`, "New opening hand"), the automation pause, end game, kick, close.
- [ ] **Step 3:** Walk the internet-play Review gate points that apply, one line each:
  - 1, the host checks are only `room_host` / `authorize`.
  - 2, the badge reads only public settings, and no new view field is added.
  - 6, `LobbySettingsIn.cedh` and `CreateGameIn.cedh` are bools, and `ClockIn` is unchanged.
  - 8, no new broad `except`; every refusal fails closed.
  - 10, the negative tests: a guest sets cEDH, the host's own undo, a forced start, the WS path.
  - 13, one ordering function and one take-back check.
  - Points 3–5, 7, 9, 11 and 12: not applicable, or the controller's, and say which.
- [ ] **Step 4:** Write the `LAN_PLAY.md` section:
  - What cEDH match fixes (the four rules), and that it needs Assisted or Full automation.
  - What stays: Add time, Give more time to reconnect, pause, the manual tools, crash recovery.
  - What is refused, in the server's words.
  - That the host can switch it off between games.
- [ ] **Step 5:** Write the `CURRENT_STATE.md` entry: what shipped, the test files, and the owner decisions still open (the automation pause, the backup-restore residual).
- [ ] **Step 6: Commit** `cEDH match: audit, LAN_PLAY section, current state`. Do not merge until the owner has read the audit file.
