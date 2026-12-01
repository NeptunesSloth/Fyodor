# Table version counter: faster big boards (design, 2026-11-30)

Status: approved by the owner (2026-11-30: "do both" = G2 design items 1 and 2; "Approved" for option B).

## Intent
Big boards and long loops are still slow after the G2 batch because Fyodor re-reads the whole table to decide whether a cached
answer is still good: `layers.statics` builds its cache key from every card for each derivation outside a read pass (6,180 of
8,783 key computations in the 602-trigger Warden batch; 21.6 s of 70 s at 80 creatures), and `Plan._mark` serialises the whole
rules state for every kept-pass check (on the Worldgorger board kept passes cost more than they save: 28.5 s on vs 23.6 s off).
A version stamp that changes on every write lets both checks be one comparison.

## Goals
1. A per-table version stamp that changes whenever anything the rules read can have changed.
2. `layers.statics` and the derived-characteristics cache reuse their result while the stamp is unchanged (item 1).
3. `Plan._mark` / kept read passes compare stamps instead of serialising the rules state (item 2).
4. Same results, byte for byte: every game, replay and save identical to today.

## Non-goals / anti-goals
- No change to save or replay format (replay without re-running Repeat is G2 item 3, not this).
- No change to what any rule derives.
- Anti-goal: a missed version change. It would silently give a wrong rules result, not a slowdown. Everything below is shaped by this.

## What the code looks like today (recon, counter-recon notes)
- Cards, zones, players, turn: changed almost only by step handlers, reached through three points (`Plan._do`, `engine.apply`,
  `replay_steps`) plus a few known exceptions (token-stack probe, table rebuilds, `rules_sync`).
- Rules state (`RulesState`, ~309 fields): changed in place at roughly 1,300-1,500 sites in ~180 files, between steps, by attribute
  assignment, container mutation (`.append`, `[k] =`, `.pop`), aliases (`log = r.turn_log; log.facts.append`), `setattr`, and
  `ops.rewrite` writing straight into `__dict__`. No chokepoint. This is why `_mark` serialises it.

## Approaches
| | A. Bump by hand at write sites | B. Self-reporting state (chosen) | C. Faster comparison only |
|---|---|---|---|
| What | Counter bumped at the 3 step chokepoints + every rules write | Counter bumped at the 3 chokepoints for the table; rules-state fields and their lists/dicts/sets report their own changes (assignment hook + tracking containers) | Keep serialise-and-compare; cache per-field hashes by object identity |
| Catches the ~1,400 rules writes | Only if every site is edited and every future one remembered | Automatically, incl. future code | n/a (still compares) |
| Risk of a silent miss | High | Low, and caught by shadow mode | None |
| Gain | Full | Full | Small (maybe a third of _mark's cost; nothing for statics) |
| Size | ~1,400 edits | One module + model wiring + ~10 special cases (`ops.rewrite`, `setattr` sites, aliased nested models) | Small |

Chosen: B. A cannot be trusted with ~1,400 scattered sites; C does not reach the statics cost, which is the larger half.

## Design (B)
- `GameState` gets a private (never saved, never sent) version stamp. Each bump draws from one process-wide counter, so a copy, a
  rebuilt table or a reloaded save never shares a stamp with a different state.
- Table side: bump in `Plan._do`, `engine.apply`, `replay_steps`, `ops.renumber`, the token-stack probe, and on any table rebuild
  (`rules_sync`, load, undo rebuild, sandbox). Replaces `Plan.writes`.
- Rules side: `RulesState` and its nested models get an assignment hook; their list/dict/set fields become tracking containers
  that bump the owning table's stamp on mutation, and stay plain lists/dicts for saving, comparing and sending. `ops.rewrite`'s
  `__dict__` writes and the dynamic `setattr` sites bump explicitly.
- `layers.statics` and `_derive` keep their results tagged with the stamp; `_mark` becomes (state identity, stamp). The global
  content-keyed caches shared across games stay as they are.

## Safety net (required, not optional)
- **Shadow mode:** the old checks (serialised `_mark`, content-built statics key) run beside the stamp and fail loudly whenever the
  stamp says "unchanged" but the old check says "changed". On in the whole test suite and in the G2 determinism script.
- The G2 determinism script (six scenarios + a 33-turn 4-player game) must give identical digests before and after; kept passes on
  vs off must agree.
- Before/after timings from the playtest scripts, measured on the branch as it is when this starts.
- If shadow mode finds misses that can't be closed generally, stop and report rather than patch case by case.

## Expected gain
Statics key work and the rules-state serialisation drop to a comparison: roughly the 21.6 s of 70 s (Warden, 80 creatures) and
most of `_mark`'s 3.8 s of 17.3 s (Worldgorger, 3 passes). Big-board per-action cost moves from growing with the square of the
board toward growing linearly.

## Left to the builder
Exact hook mechanism (pydantic `__setattr__` vs descriptors), the container classes, which nested models need the hook, test layout.

## Outcome (2026-11-30)

Shelved before step 2. Profiling after the G2 batch showed the counter could save about 5 s of 51 s on the Soul Warden
case (80 creatures) and 0.6 s of 3.9 s on a 300-permanent board, while every write would get slower and copies would cost
about twice as much. Step 1 was built and reverted (21530742). The owner chose to fix the measured hot spots instead.
