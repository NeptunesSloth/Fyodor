# cEDH match mode: audit

Branch `cedh-match-mode`, head `17aabc91` (before this documentation commit), built on `main` at `a31411bf` (the base for every comparison below).
Plan `docs/superpowers/plans/2026-11-25-cedh-match-mode.md`; spec `docs/superpowers/specs/2026-11-25-cedh-match-mode-design.md`
(approved 2026-11-25; owner 2026-11-26: closing a cEDH table and loading an older autosave is refused too); execution ledger
`.superpowers/sdd/2026-11-25-cedh-match-mode/progress.md`. Figures below were produced by the command named beside them on 2026-11-27.

| Task | Commits |
|---|---|
| 1 The lobby flag, its pinned mulligan and clock, the start blocker | `6391f94d` |
| 2 d20 first player at the start and every rematch, seating kept | `e40f68d9` |
| 3 No undo, redo, undo request or restart, for anyone | `a65e3842`, fix `c5aef50f` |
| 4 No restore, hand save, snapshot, load or backup restore over a running match; recovery kept | `bf1e98d8`, fix `4a2c8276` |
| 5 The clock can't be switched off or changed mid-game; add time and grace stay | `0d4693ba` |
| 6 The badge, the lobby toggle and its locked settings | `806d0a3d` |
| 7 The table badge; undo, saves, restores and clock controls say why they are locked | `17aabc91` |
| Security pass: M1 a durable backup guard, M2 no `reset_deck` / `load-deck`, L1 a strict `cedh` flag | `80538537` |

`git diff --stat 8a90344..17aabc9` → `41 files changed, 1139 insertions(+), 91 deletions(-)` (the plan and spec commit is the base of the range).

## What the branch does beyond the plan

- **Every client-sent `restart_game` is refused at a cEDH table** (Task 3 fix `c5aef50f`), whatever its `first` / `fresh` fields,
  in `resolve()` (`resolve.py:82`). The plan's condition was field-based; the host could send `fresh: true`. Only the engine's own
  727 restart (Karn Liberated, trusted) still goes through (`test_cedh_take_backs.py::test_karn_still_restarts_a_cedh_game`).
- **`/saves/{id}/load` refuses any cEDH save** (Task 4; owner's decision, no longer open): older autosaves after closing, and an
  imported package's save too. Crash recovery loads the checkpoint itself, not through the route.
- **A restored backup never rebuilds a cEDH table** (Task 4 fix `4a2c8276`, made durable by the security fix `80538537`). Before a
  staged backup is swapped in at start-up, `backup.forget_cedh_tables` deletes the cEDH games' live-table rows from the staged
  `app.sqlite` itself, so `recover_rooms` has nothing to rebuild one from, on that start or any later one. This **closes** the residual the brief and the first ledger ruling had left for the owner. Taking backups
  stays allowed; normal crash recovery (no restore) is unchanged.
- **No `reset_deck` and no `load-deck` at a cEDH table** (security fix `80538537`): a player's do-over (life back to the start,
  every card gathered, a fresh 7, or a new deck) is refused for every seat, the host included.
- **The history dialog also hides "Undo this step" and "Undo back to here" under cEDH** (Task 7), as well as the restore items.

## Gate results

Run from `backend/` with Fyodor-main's environment (`..\Fyodor-main\backend\.venv\Scripts\python.exe`, `PYTHONPATH` set to this
worktree's `backend`). The base counts came from a temporary `git worktree add --detach … a31411bf`, run the same way and removed
afterwards (`git worktree list` no longer shows it).

| Check | Command | Head `17aabc91` | Base `a31411bf` | Verdict |
|---|---|---|---|---|
| ruff | `python -m ruff check . --output-format concise` | `Found 10 errors.` | `Found 10 errors.` | **No new error.** |
| mypy | `python -m mypy app tools` | `Found 304 errors in 15 files (checked 1194 source files)` | `Found 304 errors in 15 files (checked 1193 source files)` | **No new error.** The one extra source file is `app/game/cedh.py`, clean. (The pre-existing `night.py` `**dict` message moved from line 246 to 260, now argument 12: Task 2 added `cedh=` to that call; it is the same message the Stage 3 audit recorded.) |
| cEDH backend tests | `python -m pytest tests/test_cedh_lobby.py tests/test_cedh_start.py tests/test_cedh_take_backs.py tests/test_cedh_restores.py tests/test_cedh_clock.py -n 2` | `41 passed in 13.47s` | | Pass. |
| Frontend typecheck | `npm run typecheck` in `frontend/` | exit 0 | | Pass. |
| Frontend tests | `npm test` in `frontend/` | `Test Files 168 passed (168)`, `Tests 1678 passed (1678)` | (Stage 3: 166 / 1669) | Pass. |
| Full backend suite | `python -m pytest -n 2` (controller) | **FULL SUITE: PASSED at 8c407503, the final head (2026-11-27, -n 3, exit 0, about 42,800 tests, 0 failed); also passed at 55d367fd before the security fixes** | | Pass. The security fixes (`80538537`) were re-run with `tests/test_cedh_*.py`, `test_backups.py`, `test_autobackup.py`, `test_recovery.py`, `test_lobby.py` and the `reset_deck` / `load-deck` test files: 243 passed. |

Independent review: done (8 task reviews, final whole-branch review, one fix wave and a scoped re-review, a security pass: 0 High, 2 Medium and 1 Low fixed, 5 Low parked for the owner).
The security pass is `.superpowers/sdd/2026-11-25-cedh-match-mode/security-review-report.md`; its fixes are in
`security-fix-report.md` beside it. The parked Lows are listed under "For the owner".

## Every route that puts an earlier state on a table

The refusal text is `cedh.NO_TAKE_BACKS` ("No take-backs: this is a cEDH match.") unless said. At the HTTP routes it is a 409; over
the socket it is `{"type": "error", "status": "REJECTED", "message": …}`. The host is refused too. `room.cedh_running` is
`started and game is not None and game.state.settings.cedh` (`hub.py:202`).

| Route | Refusal | Test |
|---|---|---|
| `POST /games/{id}/undo`, `/redo` | `undo_rights.refusal` checks `cedh.take_back_refusal` first, for any op, any actor, any undo policy | `test_cedh_take_backs.py::test_undo_and_redo_are_refused_for_everyone` |
| WS `undo` / `redo` | same function (`games.py:2218`); the socket error carries the message | `::test_socket_undo_is_refused` (exact error frame) |
| `POST /games/{id}/history/{n}/undo` ("Undo back to here") | `GameSession.undo_to` → `undo_rights.check_take_backs` | `::test_undo_back_to_here_is_refused` |
| `POST /games/{id}/test/take-back` | the same `undo_to`; a test table (a target dummy or test opponent) is never cEDH (Sandbox is never cEDH, Task 1), so it is unreachable, and refused anyway | `::test_undo_back_to_here_is_refused` (calls `session.undo_to` directly, "the path `/test/take-back` uses") |
| `POST /games/{id}/undo-request` | `undo_requests.request` refuses before any other check; `ask` returns `None`, so the view never offers to ask (`undo_ask` is `null`) | `::test_requests_are_refused`, `::test_view_never_offers_to_ask` |
| `POST /games/{id}/snapshots/{id}/restore` | `restore_state` (`handlers/players.py:203`) refuses, whatever brings the state | `test_cedh_restores.py::test_snapshot_and_history_restores_are_refused` |
| `POST /games/{id}/history/{n}/restore` | the same `restore_state` | the same test |
| `POST /games/{id}/snapshots` | 409 while `room.cedh_running` (`games.py:1596`): a snapshot is only a point to go back to | `::test_hand_save_and_snapshot_are_refused` |
| `POST /games/{id}/save` | 409 while `room.cedh_running` (`games.py:567`): the same; the autosaves crash recovery uses go on | `::test_hand_save_and_snapshot_are_refused` (only autosaves of this game exist afterwards) |
| `POST /saves/{id}/load` | 409 for any save whose state is cEDH, and for any save loaded over a running cEDH table; checked before anything is closed (`games.py:698`) | `::test_loading_over_a_running_cedh_table_is_refused` (a cEDH save, and a casual save of the same game over the running match); `::test_an_older_cedh_autosave_cannot_be_loaded_after_closing` (every older autosave after closing, and an imported package's save) |
| `POST /backups/{name}/restore` and `POST /backups/restore` | 409 while any cEDH table runs (`backups.py:89`, `cedh_block`), naming the table: "… Go back to the lobby or close “Friday” before restoring a backup." | `::test_backup_restores_are_refused_while_a_cedh_table_runs` (both routes; allowed again once the table is closed) |
| `reset_deck` (any fields: `reset_life`, `draw`), by any seat or the host, through `/actions` or the socket | refused in `resolve()` while `state.settings.cedh` (`resolve.py:86`), trusted or not | `test_cedh_take_backs.py::test_reset_deck_is_refused_for_everyone` (parametrised over the fields; life, hand and history unchanged) |
| a client `mulligan` ("New opening hand": the hand shuffled away and a new one drawn) | refused in `resolve()` at a cEDH table (`resolve.py:90`) once the opening hands are done (`state.pregame` missing or `finished`), and always when it names another seat's hand (`player` not the sender). The opening hands' London mulligan (`mulligan_take`, `mulligan_keep`, `mulligan_bottom`) is a different action and is untouched | `test_cedh_take_backs.py::test_a_mid_match_mulligan_is_refused` (the seat and the host; hands unchanged), `::test_another_seats_mulligan_is_refused_even_in_the_opening_hands`, `::test_the_london_mulligan_still_works_at_a_cedh_table`, `::test_a_casual_mid_game_mulligan_still_works` |
| `POST /games/{id}/load-deck` (a new deck, fresh life and 7) | 409 while `room.cedh_running`, before the deck is imported (`games.py:1643`); `load_deck` is also refused in `resolve()` | `::test_load_deck_is_refused_for_everyone` (the seat and the host); both still work at a casual table: `::test_reset_and_load_deck_still_work_at_a_casual_table` |
| the host's `restart_game` (and every client's) | refused in `resolve()` for any client-sent `restart_game` at a cEDH table, whatever `first` / `fresh` / `draw` | `test_cedh_take_backs.py::test_host_restart_is_refused`, `::test_host_restart_is_refused_whatever_its_fields` (parametrised over the fields) |

**The restart exception.** The engine's own 727 restart (Karn Liberated) is trusted and still restarts a cEDH game: it is a card's
effect, not a way back. `::test_karn_still_restarts_a_cedh_game`.

**Not refused, with the reason**

- **Crash recovery** (`Services.recover_rooms`): it rebuilds the table at its latest state, not an earlier one, so it is not a
  take-back; refusing it would lose a game to a power cut. It keeps the table locked (`test_cedh_restores.py::test_crash_recovery_keeps_a_cedh_table_locked`).
- **Autosave**: writes the latest state, never loads one. Autosaves of a cEDH game exist, but `/saves/{id}/load` refuses them.
- **`POST /packages/import`**: adds a save only; it puts nothing on a table. Loading that save is refused (above;
  `test_an_older_cedh_autosave_cannot_be_loaded_after_closing` imports one and is refused on load).
- **Taking a backup** (`POST /backups`): it reads, it changes no table. Restoring one is refused (above) and, at the next start,
  cannot rebuild a cEDH table (below).

**Refused by the owner's decision:** close the table, then load an older autosave of it: `/saves/{id}/load` refuses any cEDH save
(owner, 2026-11-26). Cost: a host cannot reopen a closed cEDH game from its autosave.

**The backup residual is closed** (it was the one "Residual, for the owner" in the brief). The path the reviewer showed was
reachable with ordinary host actions: take a backup mid-match, finish or close the table, restore the backup, restart Fyodor; at
start-up `recover_rooms` rebuilt the live table from the backup's journal, an earlier state of the match. Now, **before** the staged
database is swapped in, `apply_pending_restore` calls `backup.forget_cedh_tables` (`backup.py:447`, called at `:493`): it reads each
live table's checkpoint with `decode` only (its `settings` read through `GameSettings`, as the game reads them, so a loose `1` is
cEDH too; no history replay) and deletes the cEDH games' `live_rooms`,
`room_journal` and `client_actions` rows from the staged `app.sqlite`. The guard is durable: it is part of the file that is moved
in, so a start that fails after the swap (the security pass's M1: the old in-memory guard crashed on a checkpoint whose history no
longer replayed, and the next, plain start rebuilt the match) leaves nothing to rebuild the match from; a start that dies before the
swap does it again (it is idempotent). A checkpoint it can't read is logged and left alone: crash recovery reads it with the same
`decode` and forgets a table it can't read, so an unreadable row never brings a cEDH table back and never stops the start. Casual
tables in the same backup still come back. Tests in `test_cedh_restores.py`: `::test_a_restored_backup_never_brings_a_cedh_table_back`
(a cEDH and a casual table in one backup, the restore applied at a second start: the casual table comes back, no cEDH table runs);
`::test_an_unreadable_table_in_a_restored_backup_never_brings_a_cedh_table_back` (the reviewer's reproduction: start-up succeeds,
no cEDH table on this start or the next, the readable casual table back); `::test_a_start_that_fails_after_the_restore_still_never_brings_a_cedh_table_back`
(the start dies after the swap, the next start has no cEDH table); `::test_an_unreadable_cedh_checkpoint_in_a_restored_backup_is_not_rebuilt`; `::test_a_loose_cedh_flag_in_a_restored_backup_is_still_a_cedh_table`
(the security re-review: `"cedh": 1` in the checkpoint). Cost if wrong: a cEDH game in progress when
the backup was taken is not revived by restoring it. What remains reachable: nothing found. The restore itself is still a
local-only admin action (`require_local`); the saves its backup holds are still unloadable through the route.

**Accepted, per the spec's Risks** (not rule changes; the table plays them by hand or the host may use them): the manual table
tools (moving cards by hand), end game, kick, close. (`load-deck`, `reset_deck` and "New opening hand" were listed here; the security
pass and its re-review showed them as a one-click do-over, and a mulligan could even empty another seat's hand, so they are now
refused, above. "New opening hand" still works during the opening hands, for one's own hand only.)

**Kept by a controller ruling, not by the spec:** the **automation pause** (`configure automation_paused`). The spec's Risks do not
list it. The controller keeps it as the host's escape hatch for an engine bug. While automation is paused the turn clock charges
nobody. The pause is logged ("automation paused"). The owner confirms or overrules this ruling (see "For the owner").

## Controller rulings, for the owner (ledger "Ruling:" lines; the owner may overrule)

1. **Commands:** run with Fyodor-main's venv, `PYTHONPATH` this worktree's backend (it has no venv, as in Stages 2-3). Cost if wrong: none.
2. **Task 4, `/saves/{id}/load` refuses any cEDH save** (owner 2026-11-26; plan edited before the start). Cost if wrong: a host can't reopen a closed cEDH game from its autosave.
3. **Backup restore (replaced).** The pre-flight ruling recorded a backup restore while no cEDH table runs as a residual for the owner,
   not refused. Task 4's review showed it reachable; the ruling was replaced by "fix it": a restored backup drops the live-table
   journals of cEDH games (since the security fix, in the staged database before the swap, so the guard is durable). Cost if wrong: a
   cEDH game in progress when the backup was taken is not revived by a restore.
4. **Task 3, every client `restart_game` is refused at a cEDH table**, whatever its fields; only the engine's 727 restart stays. The
   spec's "no way back at all" outranks the plan's field-based condition; the check is cEDH-scoped (in `resolve()`), casual tables
   unchanged. Cost if wrong: none for casual tables; a cEDH table can't use the test-table fresh restart (test tables are never cEDH).
5. **Task 6, screenshots and `impeccable`:** only if a browser can be driven without new tools, else a human checklist. Playwright
   screenshots were taken; `impeccable` is not installed, so the critique was by hand against `fyodor-ui-design`, plus the reviewer's
   screenshot check. Cost if wrong: a visual defect caught at the owner's look.
6. **Security fix, `reset_deck` and `load-deck` refused at a cEDH table** for every actor, the host included (they had been accepted
   as manual tools). Cost if wrong: a seat whose deck failed to load mid-match can't reload it; the host ends the game instead.

## The 13-point review gate (those that apply)

File and line numbers are as of `17aabc91`.

1. **Met.** The host checks added are only the existing ones. The lobby `cedh` field goes through the lobby PATCH (`room_host`,
   host only); the clock route keeps its `room_host` / `authorize`; the new route-level refusals (`/save`, `/snapshots`,
   `/saves/{id}/load`, `/backups…`) add no host test of their own; they refuse everyone. `git grep -n "\.is_host(" -- backend/app/api` is unchanged. Test: `test_cedh_lobby.py::test_only_the_host_sets_cedh`.
2. **Met.** The badge reads `view.game.settings.cedh` and the lobby's `cedh`, both public settings the table already shows to
   every viewer; no view field is added (`::test_the_lobby_view_and_preview_say_cedh`, `test_cedh_take_backs.py::test_view_never_offers_to_ask`
   read the existing view). The d20 rolls are public, as the pod rule's already are.
3. **Not applicable.** No token anywhere in the branch and no new log line with request data. Two log lines name a table id
   (`backup.py`, `Restore: not bringing back cEDH table %s from the backup` and the unreadable-checkpoint warning): a server-generated
   id, no token. The controller's pass covers it.
4. **Not applicable.** No token or secret is made, stored or compared.
5. **Not applicable.** No secret is configured or defaulted.
6. **Met.** `LobbySettingsIn.cedh` is `StrictBool | None` and `CreateGameIn.cedh` is `StrictBool` (`games.py:840`, `:252`; the
   security pass's L1: `"yes"` or `1` is a 422, `test_cedh_lobby.py::test_cedh_is_a_strict_boolean`); `ClockIn` and
   `ClockSettings` are unchanged (the same `extra="forbid"` bounds). The server pins the mulligan and the clock when the flag is
   on (`lobby.py:81`), so a client cannot set a conflicting value. Tests: `test_cedh_lobby.py::test_turning_cedh_on_pins_the_mulligan_and_the_clock`,
   `::test_pinned_while_on_and_free_after`, `::test_old_records_load_casual`.
7. **Not applicable.** The branch adds no `innerHTML` and no raw HTML; the badge and reason lines are React text. The controller's
   final pass may confirm with `git diff 8a90344..HEAD -- frontend/src | grep -c "innerHTML\|dangerouslySetInnerHTML\|javascript:"`.
8. **Met.** No new broad `except` and no `suppress`. The one new `try` (`backup.forget_cedh_tables`, around `decode` of one
   checkpoint) catches `(ValueError, LookupError, TypeError, AttributeError)` (`SaveFormatError` is a `ValueError`), logs and
   `continue`s, leaving `recover_rooms` to forget an unreadable table as before. Every
   refusal fails closed: `cedh_running`, `settings.cedh` and `take_back_refusal` are checked first, before anything changes, and a
   missing game or unstarted table is "not running", so the casual path is never reached by a cEDH table.
9. **Not applicable.** No new dependency or downloaded binary (`git diff 8a90344..HEAD -- backend/pyproject.toml frontend/package.json frontend/package-lock.json` is empty). The controller's pass confirms.
10. **Met.** The negative tests: a guest sets cEDH, refused (`test_cedh_lobby.py::test_only_the_host_sets_cedh`); the host's own undo
    refused (`test_cedh_take_backs.py::test_undo_and_redo_are_refused_for_everyone`); a forced start with automation off refused
    (`test_cedh_start.py::test_cedh_start_refuses_automation_off_even_forced`); a chosen first player refused / ignored
    (`::test_cedh_ignores_the_pod_rule_and_a_chosen_first_player`); the WS path
    (`test_cedh_take_backs.py::test_socket_undo_is_refused`); the host's restart in every field combination; the host's clock-off
    and clock changes (`test_cedh_clock.py::test_the_host_cannot_turn_a_cedh_clock_off_or_change_it`); every restore, load and
    backup route above. Each task's report holds its RED and GREEN runs.
11. **Met.** ruff 10 = base 10; mypy 304 = base 304 (also after the security fixes); the full backend suite passed at `55d367fd`
    (controller, -n 2, about 42,800 tests, 0 failed); the security fixes were re-checked by the touched test files (243 passed); the
    frontend typecheck and 1678 frontend tests pass. Bandit, pip-audit and npm audit are not re-run for this branch (no dependency change, the controller may).
12. **Met.** The final whole-branch review, its fix wave and re-review, and the security pass (0 High; 2 Medium and 1 Low fixed in
    `80538537`; 5 Low parked for the owner, below).
13. **Met.** One ordering function: `cedh_first` (`multiplayer/night.py:65`) serves the start (`games.py:1374`) and the rematch
    (`night.py:204`); one take-back check: `cedh.take_back_refusal`, used by `undo_rights` (both functions), `undo_requests`
    (`ask`, `request`) and `restore_state`. One clock check: `cedh.clock_refusal`, in `change_clock`. No new `Lock`, `Semaphore`
    or `Queue`; no new rate limiter. Test: `test_cedh_start.py::test_rematch_rolls_again_with_fresh_banks`.

## What shipped

Server: `app/game/cedh.py` (the messages, `take_back_refusal`, `clock_refusal`); `LobbySettings.cedh` / `GameSettings.cedh`
(old saves and records load casual); the start blocker (automation off, a chosen first player); `cedh_first` for the start and every
rematch; the refusals listed above; `configure` refuses an `undo_policy` change and `automation: "off"`; the host clock route
refuses switching the clock off or changing bank, buffer or at-zero (**Add time** and **Give more time to reconnect** stay).
Frontend: `game/cedh.ts` (the server's words), `CedhChip` badge in the lobby header and top bar, the lobby toggle (`CedhSetting`)
with the mulligan, turn-order and clock fields locked and a reason line, undo / redo / history / snapshots / saves / clock
controls off with the reason under cEDH.

## Remaining risks

1. An engine or card-script bug at a cEDH table cannot be rolled back (spec: the table fixes it by hand or ends the game).
2. A cEDH game cannot be reopened from its autosave after the table closes (owner's decision).
3. The deferred minors in the ledger (Tasks 2, 5, 6, 7): see "For the owner".

## For the owner

Open decisions (also in `docs/CURRENT_STATE.md`):

- **The automation pause stays available** at a cEDH table (`configure automation_paused`), by a controller ruling: it is the
  host's escape hatch for an engine bug. The spec's Risks do not list it. While automation is paused the turn clock charges
  nobody. Confirm the ruling, or say if the pause should be refused at a cEDH table or should keep charging the active player.
- **Deferred UI minors** (ledger, Task 7): CSS dims fields during a clock change at casual tables too; the "An optional clock…"
  footer and the Table-section Undo hint now have cEDH wording (final review I3); the clock-row test counts three locked controls without
  naming them; the "no take-backs (cEDH)" hint lives in `TopBar.tsx` rather than `cedh.ts`. Task 6's five minors
  (`task-6-review.md`): no test for the `SettingsDialog` cEDH draft wiring (`LobbyScreen.tsx` ~311-315), small accessibility, CSS-scope and wording points.
  Task 5's: `test_cedh_clock.py:92` duplicates the `on=False` case in the loop at `:88`. Task 2's four Minor (`task-2-review.md`).
- **The importer's restart button** (`TableImporter.tsx:194`) shows no reason under cEDH; the server refuses the restart (Task 3's fix).
  The same holds now for **Reset my deck…** (`TopBar.tsx:237`), the importer's reset (`TableImporter.tsx:189`) and its load-deck:
  the server refuses them with the no-take-backs words, but the buttons are not hidden or explained under cEDH.
- **Security pass, five Low findings parked** (`security-review-report.md`; host-only or by-reading, none a take-back by a seat):
  - **L2** the automation pause turns the locked clock off in practice (nobody is charged while paused): the open ruling above.
  - **L3** other host-only rule changes stay allowed mid-match through `configure` (`allow_test_objects`, Full / Assisted,
    `card_permissions`, `auto_commander_tax` …): logged rule drift, not a take-back. Refuse `allow_test_objects: true` at least?
  - **L4** the backup-restore refusal is time-of-check only: a restore staged while the table is in the lobby is applied at the
    next start even if a cEDH match started meanwhile (the match is wiped, not taken back; the durable guard drops it). Refuse
    `lobby/start` with cEDH while a restore is pending, and re-check after an upload?
  - **L5** the start-up guard replayed every live table's history a second time: **resolved by the M1 fix** (it now reads the
    flag with `decode` only); listed as parked by the pass, nothing left to do.
  - **L6** a cEDH table that comes back without a clock (an older or damaged crash record) gets no lock on its first clock
    setting: the host could set any bank or buffer once. Restore the clock from `GameSettings`, or refuse non-default values?
- **Casual tables: any seat can still mulligan another seat's hand** (pre-existing, not changed). `mulligan` is exempt from the card
  permissions (`table_rights.py:82`) and its handler (`handlers/zones.py:346`) takes any `player`, so at a casual table a seat can
  send `{"type": "mulligan", "player": "p1", "draw": 0}` and empty Alice's hand. Only cEDH tables refuse it now. Refuse it
  everywhere (own hand only)?

## Before merging

1. **FULL SUITE: PASSED at 8c407503, the final head (2026-11-27, -n 3, exit 0, about 42,800 tests, 0 failed); also passed at 55d367fd before the security fixes.**
2. **Independent review: done (8 task reviews, final whole-branch review, one fix wave and a scoped re-review, a security pass: 0 High, 2 Medium and 1 Low fixed, 5 Low parked for the owner).**
3. Look at the lobby toggle, the badge and the locked controls (Task 6's screenshots were taken with Playwright; the `impeccable`
   critique was not run: the tool is not installed).
4. The owner overrules or accepts the rulings above, including the controller's ruling that keeps the automation pause.
5. Merge after Stage 3 (this branch is built on `main` with Stage 3 merged). Do not merge until the owner has read this file.
