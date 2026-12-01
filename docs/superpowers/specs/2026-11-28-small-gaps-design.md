# Small gaps: the clock's target choice, a night's games in Pod stats, notes cleanup

Date: 2026-11-28. Status: approved by the owner (2026-11-28: "approve", "no 4" — Spectator Points is not part of this and
is not queued).

## Intent

Close the small gaps left after internet play and cEDH so the pod's game nights behave sensibly and the project notes are
true. Two behaviours and one notes fix.

## Goals

1. **The turn clock picks sensible targets.** When a player's clock runs out and Fyodor acts for them
   (`app/game/clock_defaults.py`), the default target depends on what the effect does:
   - harmful effect: an opponent's permanent, then an opponent, then the player's own permanent, the player last;
   - helpful effect: the player's own permanent, then the player, then other players' things;
   - unknown effect: today's order, unchanged.
2. **Pod stats groups a night's games.** Pod stats shows games grouped by night, each night listing its games in order with the winner of each; the per-game
   elimination order and final board stay as they are.
3. **Notes are true.** `docs/CURRENT_STATE.md` says the Ian Malcolm "castable from exile" marker is not built. It is
   (`ExileCastablesRow.tsx`, `ZonePile.tsx` badges, `rules/view.py` hints). Fix the line, and the "elimination order in
   Pod stats" line.

## Non-goals

- Spectator Points and the Cosmetics Locker (owner: no).
- A harmful/helpful tag on every card effect in the rules engine.
- Any change to what the clock does besides ordering targets.
- New Pod stats numbers (win rates per night, etc.).

## Anti-goals

- The clock making a choice that eliminates or concedes for the timed-out player (Stage 3 rule; stays).
- The clock's choice differing between the live game and a replay (`replay_matches` must hold).
- Old saved results failing to load or vanishing from Pod stats because they have no night.

## Constraints

- Project policy `.claude/skills/fyodor-game-development/SKILL.md`: server authoritative; no hidden information in any
  view; new stored fields have defaults so old data loads; every behaviour has a scenario test, `replay_matches` and a
  save/load round trip. UI work follows `.claude/skills/fyodor-ui-design/SKILL.md`.
- Reuse, don't duplicate: the harmful/helpful classification already exists for the computer opponent
  (`app/game/bot.py` `_HARM` / `_HELP`, `_kind`, `_kind_of`). The clock must use the same classification through one
  shared function, not a copy.
- No storage change: a result's `game_id` already names its night. `Night.result_key` (`app/multiplayer/night.py`) gives
  game 1 the room id and later games `<room id>#<n>`, so the night is the part before `#`. Old results group the same way.

## Approaches

**Clock target choice**

| | A. Reuse the computer opponent's text check (chosen) | B. Tag every effect in the rules engine |
|---|---|---|
| What it is | Move the bot's harm/help classification to a shared module; the clock asks it about the decision's source | Each effect definition carries harmful/helpful |
| Accuracy | Good on plain removal/pump text; "unknown" otherwise | Exact |
| Size | One shared function, a ranking change, tests | Thousands of card definitions |
| When wrong | Falls back to today's order | n/a |

Chosen: A — small, and its failure mode is the current behaviour.

**A night's games**

| | A. Read the night from the result's game ID (chosen) | B. A new night column | C. Group by date in the page |
|---|---|---|---|
| What it is | The part of `game_id` before `#` is the table; `#n` is the game's number that night | `game_results.night_id`, a migration | The page groups results by calendar day |
| Old results | Grouped correctly | Ungrouped | Grouped by guess |
| Size | One derived field, a grouping function, the page | A migration, plumbing, and the same | The page only |
| When wrong | A table left open for days counts as one night (the heading shows both dates) | Same | Two pods in one day merge; a night past midnight splits |

Chosen: A. (Found while planning, 2026-11-28: the ID already carries the night. It replaces the night column in the design
the owner approved; the owner sees the same thing, and old results are grouped too.)

## Left to the builder

- Where the shared harmful/helpful function lives and its exact signature; how the clock finds the effect text for a
  decision (`Decision.source_id`, the prompt, `resume`).
- The Pod stats layout for a night (a heading with the date and the games beneath it is enough).
