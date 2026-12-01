# cEDH match mode

Date: 2026-11-25. Status: approved by the owner (2026-11-25). Builds on Stage 3 (the turn clock, merged into `main`).

## Intent

The pod wants a competitive Commander (cEDH) setting where the rules are fixed before the game and cannot drift during it.
The owner described a cEDH match as: **random turn order by d20, the Commander London mulligan, and no take-backs** — and
"that's when timers matter", so the turn clock is part of it. The point is fairness and pace: nobody gets a do-over, nobody
can stall, and nobody can quietly change the rules once cards are drawn.

## Goals

- The host turns on **cEDH match** in the lobby of a LAN Commander table. The table then plays under fixed rules:
  1. **Turn order by d20:** every seated player rolls a d20 on the server; the highest roll goes first (ties re-roll among
     the tied players only); the others follow the seats clockwise from that player (seating is not reshuffled).
  2. **Commander London mulligan:** the existing `commander_london` preset (London mulligan, first mulligan free).
  3. **No take-backs:** undo and redo are refused for everyone, the host included, and undo *requests* to the table are
     refused too.
  4. **Turn clock on:** the Stage 3 turn clock is required (see "Clock" below).
- Once the game starts, none of these can be turned off or changed at that table — not by the host, not by `configure`.
  The host keeps the clock's fairness tools: **Add time** and **Give more time to reconnect**.
- Every player (and spectator) sees that the table is a cEDH match: a "cEDH" badge (icon + text) in the top bar and the
  lobby header, with a short "what that means" line.
- The rolls are public, as the pod rule's d20 rolls already are (the lobby/table shows who rolled what).

## Non-goals

- Tournament rounds, a round timer, extra turns, points for wins/draws, pairings, intentional draws, a match spanning several
  games. (The owner chose "one game under strict settings" — round structure would be a separate design.)
- Deck legality checks beyond what Fyodor already does (banlist, proxies, "cEDH-legal" lists).
- Judges, warnings or penalties.
- Changing how a casual table works: everything here is opt-in per table.

## Anti-goals

- A cEDH flag the host can quietly switch off mid-game — the whole value is that the rules are locked.
- Any take-back sneaking in by another door (redo, an undo request, a history restore).
- A clock that makes a player lose (inherits Stage 3's: the clock never concedes or eliminates).

## Constraints

- Project policies in `.claude/skills/fyodor-game-development/SKILL.md`: server authoritative; hidden information never
  leaks; new state has defaults so old saves load (`cedh: false`); every behaviour has a scenario test, `replay_matches`
  and a save/load round trip.
- Reuse, don't duplicate (spec anti-goal from internet play): the d20 roll is `multiplayer/night.py` `roll_order`
  (server-side, ties re-roll among the tied); the mulligan is the `commander_london` preset (`app/game/mulligan.py`);
  undo is `app/game/undo_rights.py` / `undo_requests.py`; the clock is Stage 3's `TurnClock` / `ClockSettings` and the
  host clock route.
- One host check (`room_host` / `authorize`); strict payloads; no new broad except.
- cEDH match is offered only where the clock is: a started LAN table, Commander format, not Sandbox, not a practice table,
  not hot-seat. (Shared over the internet is fine — it is a LAN table.)

## Approaches considered

| | A. Lobby preset | B. Enforced match mode (chosen) |
|---|---|---|
| What it is | A "cEDH" button fills in the mulligan, first player, undo and clock settings | A `cedh` flag saved with the table; the server enforces it |
| Mid-game | Anyone with the setting can change it back | Locked: undo refused for everyone; mulligan/turn order/clock can't be switched off |
| Visible to players | No | A "cEDH" badge for everyone |
| Size | Lobby screen only | Lobby, game settings, undo checks, the clock route, the start path, the UI badge, tests |

**Chosen by the owner: B (enforced)** — "no take-backs" means nothing if undo can be turned back on, and a locked, visible
mode is what makes a competitive game feel fair.

## How it works (decided)

- **State:** `LobbySettings.cedh: bool = False` (lobby) and `GameSettings.cedh: bool = False` (game, so it saves with the
  table and old saves load as casual). The lobby route accepts `cedh` from the host only; turning it on sets the
  mulligan rule to `commander_london`, turns the clock on with the current (or default) clock settings, and the lobby UI
  shows the mulligan and clock settings as locked while cEDH is on.
- **Start:** when `cedh` is on, `start_game` computes the turn order with `roll_order` over the claimed seats, takes the
  first key as the first player, keeps the claimed seats' order, and starts with `first_player` = that seat (the existing
  `first` index). The rolls are recorded where the pod rule records them (`night.rolls`, `night.order_source = "d20"`), so
  the existing public roll display shows them. (The pod rule's "winner goes last" does not apply in cEDH mode: every game
  of a cEDH table rolls.)
- **No take-backs, no way back at all (owner, 2026-11-25: "no way back at all"):** `undo_rights` refuses undo and redo
  when `settings.cedh` (message: "No take-backs: this is a cEDH match."), for every actor including the host;
  `undo_requests` refuses to open a request with the same message. Every other route that puts an earlier state on a
  running cEDH table is refused the same way, the host included: "Restore from here" / history restore / `RestoreState`,
  loading any save over a running cEDH table, loading any cEDH save at all (owner, 2026-11-26: closing a cEDH table and loading
  one of its older autosaves is refused too), and restoring a backup over it. Saving a cEDH game by hand is refused too
  (a hand save is only useful as a point to go back to); the autosave/crash record stays. **Crash recovery is kept:** it
  restores the latest state of the table, not an earlier one, so it is not a take-back. The accepted cost: an engine or
  card-script bug at a cEDH table cannot be rolled back — the table fixes it by hand with the manual table tools, or ends
  the game.
- **Locked settings:** while a cEDH game runs, `configure` refuses changes to `undo_policy`, the mulligan rule and the
  turn-order setting; the host clock route refuses `settings` changes that would turn the clock off or change the bank,
  buffer or at-zero mode (message: "The turn clock is part of this cEDH match."). **Add time** and **Give more time to
  reconnect** keep working.
- **Clock (my call, owner may overrule):** required in cEDH mode; defaults bank 25 minutes, buffer 30 seconds, at zero
  "Act for the player" (Stage 3's defaults). The host may set different values in the lobby before the start; once the
  game starts they are locked.
- **Badge:** a "cEDH" chip (icon + text, keyboard-focusable title "cEDH match: d20 turn order, Commander London mulligan,
  no take-backs, turn clock on") in the top bar and lobby header for every viewer, following `fyodor-ui-design`.
- **Rematch / back to lobby:** keep `cedh` (a rematch is another cEDH game: a new d20 roll, fresh clock banks). **Between
  games the host may switch cEDH off** (owner, 2026-11-25: "no" to locking it until the table closes): back in the lobby
  the cEDH toggle is the host's again, and the next game starts casual if it is off. The lock holds only while a game runs.
- **Rematch turn order (my call):** exactly as at the start — the roll only picks the first player; the seat order carries
  over from the previous game. A cEDH rematch does not use the pod rule's "winner goes last" or its roll-order reshuffle
  (`Night.plan`); the start and the rematch share one cEDH ordering function so they give the same result.
- **What "locked" covers (my call):** only settings that can change mid-game today: `configure`'s `undo_policy`, and the
  host clock route's clock settings. The mulligan rule and turn order are fixed at the start and nothing changes them
  mid-game, so there is nothing more to lock there.

## Left to the builder

- The exact list of routes that put an earlier state on a table (history restore, `RestoreState`, save loads, backup
  restores) — find and refuse them all for a running cEDH table, with a test each.
- Where the "locked" state shows in the lobby UI (disabled controls with a reason line is fine).
- Whether the lobby's turn-order select is hidden or shown disabled when cEDH is on.

## Risks that remain

- A host can still end the game, kick a player, or close the table — those are not rule changes, and the spec gives the host
  those powers.
- Manual table tools (moving cards by hand) remain available, as at any table; cEDH mode does not police them.
