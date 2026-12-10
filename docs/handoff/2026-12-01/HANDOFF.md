# Handoff 2026-12-01: deck playtest findings to fix

Written for a cloud session picking this work up with no other context. Everything it needs is in this folder and on
the branch `release-2026-12-01`.

## State

- **Branch:** `release-2026-12-01` (pushed). It holds three lines of work:
  - the small-gaps loop fixes (Rakdos and Vivi playtests, speed fixes);
  - `lent-own-stat-mana` (merged at 4e605a16);
  - `cedh-match-mode` (merged at 81e14847).
- **Pull request:** one PR from `release-2026-12-01` into `main`, opened by the owner. Its description is in the owner's
  hands. Never merge into `main` or push to `main` without the owner asking.
- **The owner's installed build:** update `2026-12-01a`, built from 4e605a16 (before the cEDH merge). Don't change
  it. Fixes made now ship in a later update.
- **Tests:**
  - **small-gaps:** the full backend suite passed. Its only failures were two tests asserting the old X = 0 refusal,
    fixed in 55d82aec, and one worker that crashed from low memory and passes alone.
  - **After the lent merge:** a focused 349-file subset passed (lent/granted abilities, mana, copy, triggers, effects,
    scripts, playtests, Repeat). The full suite was stopped at 24% with no failures.
  - **After the cEDH merge:** nothing has run yet. **First job: run the full backend suite and the frontend checks on
    this branch, then fix anything that fails.**

## Working rules (the owner's)

- Fix every finding, then report. Don't stop to ask unless a fix needs a design decision only the owner can make.
- Test first: write a failing test with real Oracle text in a `backend/tests/fixtures/*.json` card fixture (see
  `test_rules_playtest_vivi_loops.py` with `fixtures/vivi_loops_cards.json`), then the fix, then the test passes.
- Fix the root cause in the shared code, not the one path a repro hit. Cite the Comprehensive Rules (`data/rules/`).
- One commit per finding. End each commit message with the session's attribution trailer.
- Determinism must hold. Replays of saved games must give identical logs; explain every state difference.
- mypy baseline is 304 errors; don't add any. ruff stays clean on changed files.
- Never push to `main`, and never merge, unless the owner asks. Pushing `release-2026-12-01` or a new branch is fine.
- No new dependencies. Never download or run third-party binaries (cloudflared included).

## Decks (links and lists)

| Deck | Commander | Archidekt | List |
|---|---|---|---|
| rakdos spell slinging | Kuja, Genome Sorcerer | https://archidekt.com/decks/15358205 | `decks/rakdos-kuja.txt` |
| Vivi is the deck for mimi | Vivi Ornitier | https://archidekt.com/decks/18274445 | `decks/vivi-ornitier.txt` |
| super clons | Adrix and Nev, Twincasters | https://archidekt.com/decks/27945162 | `decks/super-clons-adrix-nev.txt` |
| elem | Omnath, Locus of Creation | https://archidekt.com/decks/19277372 | `decks/elem-omnath.txt` |

The lists are exported from the owner's library on 2026-12-01 and win over Archidekt if the two differ.

## Repro scripts

`repros/` holds the playtest scripts: `lib/combo_lib.py` (the harness), plus `landfall/`, `clone/`, `vivi/` and
`rakdos/`.
- **Card data:** the harness needs a full card database. From `backend/`, run
  `python -m tools.update_cards` (Scryfall bulk download, about 80 MB). Then set `FYODOR_CARD_DATA` to the folder
  holding `cards.sqlite`.
- **How to run:** `PYTHONPATH=<repo>/backend PYTHONHASHSEED=0 python repros/landfall/repro_hydra_steps.py`.
- `landfall/playgame.py` reads the owner's local app database. Point it at `decks/elem-omnath.txt` instead, or skip it.
- **Turn repros into tests:** the repros are evidence, not tests. Each fix needs its own test with a card fixture.

## Findings to fix

### Omnath landfall ("elem")

What works: Omnath's 1st/2nd/3rd-land counting and its resets, Annie Joins Up / Elesh Norn doubling, Scapeshift with
Scute Swarm / Avenger / Mossborn Hydra, Ashaya + Ancient Greenwarden, Amulet + Selesnya Sanctuary with Repeat, and Lotus
Cobra + Perilous Forays by hand. Two bot games of 8 and 14 turns ran with no problems.

1. **Soft lock: Mossborn Hydra with about 400k counters.**
   - **Cause:** doubling its counters takes more than the engine's 400 steps per action, because one counter step adds
     at most 1000 counters.
   - **Effect:** every land play is then refused ("The rules engine stopped: too many steps for one action"). Passing
     priority with the Hydra trigger on top fails every time.
   - **Expected:** the ability resolves (608.2, 122.6). Add any number of counters in one step, or make the step limit
     not count the parts of one counter event.
   - **Repro:** `repros/landfall/repro_hydra_steps.py` (100k counters, then 3 lands).
2. **Repeat refuses the Perilous Forays loop:** "it needed a different choice".
   - **Cause:** the recorded sacrifice names the Elemental token made in the iteration before, and `_same_roles`
     returns None, so Repeat can't stand in the new token.
   - **Expected:** Repeat follows a token the loop itself made, the same way stand-ins already work for answer loops.
     Sacrificing a token the loop just made is a common pattern.
   - **Repro:** `repros/landfall/t7_forays.py 10 20`.
3. **Auto-pass skips the Amulet of Vigor + bounce land play.**
   - **Effect:** with default settings (hold priority on too), ordering the triggers auto-resolves Amulet's untap and
     Omnath and goes straight into the bounce choice. The player never gets priority with the untapped Selesnya
     Sanctuary, so its mana is lost. It works only with full control on.
   - **Expected:** priority after each resolution (117.3b), and a chance to activate mana abilities (605.3a). Auto-pass
     must stop when the player has a new untapped mana source and a pending choice that removes it.
   - **Repro:** `repros/landfall/repro_amulet_autopass.py`.
4. **Slow at scale, about 0.1 s per trigger.**
   - Scapeshift for 12 with Elesh Norn, Scute Swarm, Avenger and Omnath (72 triggers) takes 7.95 s in one action.
   - One land with 25 Swarms and Elesh (52 triggers) takes 5.74 s.
   - Each Swarm token is its own object.
   - **Repro:** `repros/landfall/t4_big.py 12 elesh [nohydra] [noavenger]`.
   - Profile it before changing anything. If the cost is board scans per trigger that derive each card outside a read
     pass, see "Known hot spots" below.

### Adrix and Nev clones ("super clons")

What works:
- Two token doublers, and Esix + Adrix with the 616.1 order prompt.
- Spark Double and Sakashima as Adrix, and copies of copies (707.9b).
- Biovisionary (including Octomancer copies) and Helm of the Host (the tokens have haste).
- Double Major, and every other copy card in the deck.
- Mister Fantastic's one draw per batch, and Biowaste Blob growth.
- Scute Swarm to 1215 with Relm's Sketching.
- Repeat on the Helm equip.
- Save and reload at 1215 tokens.

Two 10-turn bot games ran with no problems.

1. **Mystic Reflection is ignored by tokens created as copies.**
   - **Setup:** Mystic Reflection on Craterhoof Behemoth, then Quasiduplicate on Biovisionary or Adrix.
   - **Actual:** the tokens enter as Biovisionary or Adrix with no prompt or note. The Adrix copies then hit the legend
     rule. A plain token (Pongify's Ape) and a cast creature do enter as Craterhoof.
   - **Expected:** the tokens enter as Craterhoof copies, or the controller chooses the order of the copy effects (616.1,
     707.9). `wave110b_mirror.py`'s notes describe the 616.1 handling for permanents entering as a copy, but token
     creation as a copy never reaches it.
   - **Check:** confirm Mystic Reflection's Kaldheim rulings for copy tokens first, and whether the reflection is used up
     by that event.
   - **Repros:** `repros/clone/repro_mystic2.py`, `repros/clone/repro_mystic.py`.
2. **Slow with big Scute Swarm boards.**
   - One Relm's Sketching resolution with 486 landfall triggers takes 11.5 s.
   - Kodama's Reach with 162 triggers takes 2.1 s, so the cost per trigger grows with the board.
   - Craterhoof's ETB with 245 creatures takes 2.0 s.
   - At 1215 tokens: one priority pass takes 0.67 s, a save round trip 1.4 s, the view 0.35 s.
   - **Repro:** `repros/clone/t4_scute.py`.
   - This is probably the same cause as Omnath finding 4; fix them together.

Not tested yet: Council of Reeds, Combine Chrysalis, Koma, Theoretical Duplication, Season of Weaving, Helm on big
boards.

### Left over from the Vivi playtest

- **Repeat slows down over a long turn,** finding 3, only partly fixed in e9a4a9cd.
  - **Cause:** a whole-state comparison keeps growing over the turn (LKI, turn_log, payments). One copy effect is also
    kept for each spell copy that has ceased to exist: 148 kB after 100 Reiterate loops.
  - **Numbers:** Hullbreaker ×30 takes 28.7 s; Reiterate + Seething Song ×100 takes 73.3 s.
  - **Why it stopped there:** pruning those exactly means checking about 400 readers. That is the shelved version-counter
    design (`docs/superpowers/specs/2026-11-30-table-version-counter-design.md`, see its Outcome section).
  - **Repro:** `repros/vivi/reit_ss.py`, `repros/vivi/hull.py`.
  - Only take this on if the targeted fixes below don't help it.
- **Storm-Kiln Artist with about 150 Treasures:** about 15 s per Reiterate loop (down from 24.5 s).
  - **Repro:** `repros/vivi/repro_treasure.py`, `repros/vivi/perf_pool.py`.

### Known hot spots (from profiling, not yet fixed)

Same pattern each time: a scan of the whole board derives every card outside a read pass (`plan.reading()`), so the
statics table key is worked out again per card.
- `replace.static_candidates`
- `triggers.graveyard_abilities`
- `sba.find`
- `capture` / `_snapshot_fields` (about 5 s in the Soul Warden ×80 profile)

The fix for `cant_gain.why_not` (97ce3f0d) shows the pattern: wrap the scan in `with plan.reading():`. These are the
likely main causes of the scale problems above. Measure before and after with the repros.

## Older open items (owner's backlog, lower priority)

- Precon playtest round B (126 precons) has not run.
- The owner's "rats" deck (Marrow-Gnawer) is 102 cards.
- Small-gaps plan `docs/superpowers/plans/2026-11-28-small-gaps.md`: Task 1 (clock target order) and Task 2 (pod stats by
  night) haven't been done.
- cEDH match mode: the owner hasn't decided whether automation should pause.
- The two-device check through a real internet tunnel is the owner's to do. It needs two real devices.

## Report back

Report per finding: fixed or not (and why not), commit, test name, and before/after numbers for the speed findings.
Then give the full suite result. Keep it short.
