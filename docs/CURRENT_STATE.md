## CEDH MATCH MODE: AN ENFORCED, LOCKED SET OF RULES FOR ONE TABLE (2026-11-27)

Branch `cedh-match-mode`, built on `main` at `a31411bf` (Stage 3 merged); not merged, and the owner reads `docs/superpowers/specs/2026-11-25-cedh-audit.md` first. Spec `docs/superpowers/specs/2026-11-25-cedh-match-mode-design.md`, plan `docs/superpowers/plans/2026-11-25-cedh-match-mode.md`. Off by default, so a pod night is unchanged; offered at LAN Commander tables only (never Sandbox, hot-seat or practice). Card coverage and the rules engine are unchanged.

**What shipped**
- The host ticks **cEDH match** in the lobby; the table then plays with a d20 for the first player (at the start and every rematch, seating kept, rolls public), the Commander London mulligan, no take-backs, and the turn clock on; needs Assisted or Full automation. Saved as `GameSettings.cedh` / `LobbySettings.cedh` (old saves load casual). `app/game/cedh.py` holds the words and `take_back_refusal` / `clock_refusal`.
- No way back, the host included: undo, redo, undo requests, undo back to here, snapshot and history restore, taking a snapshot, a hand save, loading any save over a running cEDH table, loading any cEDH save at all (owner 2026-11-26), restoring a backup while a cEDH table runs, every client-sent `restart_game` (only the engine's own Karn restart stays), `reset_deck` / `POST /load-deck` for every seat and the host (security pass M2), and a client `mulligan` ("New opening hand") once the opening hands are done or for another seat's hand (security re-review; the opening hands' London mulligan is unchanged). A backup restored at start-up loses its cEDH games' live-table rows in the staged `app.sqlite` before the swap (`backup.forget_cedh_tables`, decode only, the flag read through `GameSettings` as the game reads it, an unreadable checkpoint logged and skipped), so none is rebuilt from a backup, even after a start that fails halfway (security pass M1; closes the residual the plan left open). `cedh` is a strict boolean in the create and lobby payloads (L1). Taking backups, autosave and normal crash recovery are unchanged.
- Locked once it starts: `configure` can't change the undo setting or switch automation off; the clock route can't switch the clock off or change bank, buffer or at-zero. **Add time**, **Give more time to reconnect** and the reconnect-grace setting stay; the grace per decision is locked. Between games the host can switch cEDH off.
- Frontend: a **cEDH** badge in the lobby and top bar, the lobby toggle with the mulligan, turn order and clock fields locked, and undo / redo / history / snapshot / save / clock controls off with the reason.

**Tests:** `backend/tests/test_cedh_lobby.py`, `test_cedh_start.py`, `test_cedh_take_backs.py`, `test_cedh_restores.py`, `test_cedh_clock.py` (55 pass after the security fixes and the re-review fix); frontend typecheck clean, 168 files / 1678 tests pass; ruff 10 and mypy 304, both equal to the base. **FULL SUITE: PASSED at 55d367fd (2026-11-27, -n 2, exit 0, about 42,800 tests, 0 failed); re-checked after the security fixes by the touched test files.** **Independent review: done (8 task reviews, final whole-branch review, one fix wave and a scoped re-review, a security pass: 0 High, 2 Medium and 1 Low fixed, 5 Low parked for the owner).**

**Owner decisions still open**
- The **automation pause** stays available at a cEDH table by a controller ruling (the host's escape hatch for an engine bug; the spec's Risks do not list it). While automation is paused the turn clock charges nobody. Owner: confirm the ruling, or refuse the pause at a cEDH table?
- The deferred UI minors (ledger, Tasks 5-7): CSS dims fields during a clock change at casual tables too; the "An optional clock…" footer and the Table-section Undo hint now have cEDH wording (final review I3, with the graveyard confirm and the extras bag note); the "no take-backs (cEDH)" hint lives in `TopBar.tsx`, not `cedh.ts`; no test of the `SettingsDialog` cEDH draft wiring; small accessibility, CSS-scope and wording points; one duplicate case in `test_cedh_clock.py`.
- The importer's restart button (`TableImporter.tsx:194`), **Reset my deck…** and the importer's reset and load-deck show no reason under cEDH; the server refuses them.
- Security pass Lows parked (audit "For the owner"): L2 the automation pause stops the clock (the ruling above); L3 other `configure` switches (`allow_test_objects` …) still change mid-match; L4 a restore staged before a cEDH start is applied at the next start; L5 resolved by the M1 fix; L6 a cEDH table recovered without a clock has no lock on its first clock setting. Also for the owner: at casual tables any seat can still mulligan another seat's hand (pre-existing, not changed).

**Docs:** `docs/LAN_PLAY.md` "cEDH match"; `docs/superpowers/specs/2026-11-25-cedh-audit.md` (every route that puts an earlier state on a table, the 13-point gate, the rulings).

## INTERNET-PLAY STAGE 3: AN OPTIONAL, SERVER-OWNED TURN CLOCK (2026-11-25)

Branch `internet-play-stage3`, built on Stage 2's final head `6b9dd82` (none of the three stages merged; merge Stage 1, then Stage 2, then this; the owner reads `docs/superpowers/specs/2026-11-25-stage3-audit.md` first). Plan `docs/superpowers/plans/2026-11-25-internet-play-stage3-turn-clock.md`. Off by default, so a pod night is unchanged; offered at LAN Commander tables only. Card coverage and the rules engine are unchanged.

**The clock (`app/game/turn_clock.py`, `app/multiplayer/turn_clock_driver.py`)**
- A bank per player (default 25 min) and an uncharged grace per decision (30 s), on the server's monotonic time; only the player the engine waits on is charged (priority, a pending decision, each undecided mulligan), never while an action resolves, while automation is off or paused, with nobody connected, or while a disconnected player has reconnect grace left (one budget per player per game, default 2 minutes plus the host's extensions, spent only while away and waited on; saved with the clock). One timer task per room acts under the existing `room.lock`.
- Lives on `GameSession.clock`, saved in the save's `extras` and the crash record, never in `GameState`: replay is untouched and undo refunds nothing. Old saves load with the clock off; a restart keeps the banks and charges nothing for the downtime.

**At zero (`app/game/clock_defaults.py`)**
- **Act for the player**: the safest legal default with its rule number (pass, keep, decline a "may" or a harmless optional cost, no attack/block beyond what must, take back a cast in progress, Assisted rules confirmations "yes", a commander to the command zone). Anything where declining harms the player, tribute, a possible elimination or a manual resolution is left to the table with one log line. A required target is a permanent where one is offered, else an opponent, never the timed-out player while anything else is legal (only them: the table). It never concedes, and never chooses a loss for the timed-out player. **Only show it**: 0:00 and nothing happens.
- A click from a view older than the clock's action is refused (`seen_revision`); a concession always goes through.

**Host and table (`api/turn_clock.py`, frontend)**
- `POST /api/games/{id}/clock` (host window only, 404 through the invite link): settings, +time, more reconnect grace, each a log notice. The lobby's **Turn clock** setting, a countdown chip on every seat plate (`0:24 · 12:31`, *Paused — reconnecting*, words not colour, no rope), and a Turn clock section in Host tools.

**The gate (audit "Stage gate")**
- ruff 10 as the base; mypy 304 vs the base's 303 (one more message on a pre-existing `night.py` line because `LobbySettings` gained a field); frontend typecheck and 1664 tests pass; bandit's 2 findings on new lines (two type-narrowing `assert`s) and the open pip/npm development-tool advisories answered; the 13-point gate walked (one literal new `except Exception` that logs and falls back, flagged for the owner).
- Not done, one line each: the full backend run (the controller's, pending); the independent review (pending); the two-device manual check and Task 7's screenshots and critique (the owner's, NOT DONE).

**Docs:** `docs/LAN_PLAY.md` "Turn clock"; `docs/UI_REFERENCE_STUDY.md` M4/G3 no longer forbid a clock (optional, off by default, no burning rope).

## INTERNET-PLAY STAGE 2: AN INVITE LINK THROUGH A CLOUDFLARE QUICK TUNNEL (2026-11-25)

Branch `internet-play-stage2`, built on `internet-play-stage1` (neither merged; merge Stage 1 first; the owner reads `docs/superpowers/specs/2026-11-25-stage2-audit.md` first). Plan `docs/superpowers/plans/2026-11-25-internet-play-stage2-invite-link.md`. The host presses **Invite over the internet** on a LAN table and sends one https link plus the password; nothing changes for a LAN night, and nothing is downloaded or started until someone presses it. Card coverage and the rules engine are unchanged.

**The provider (audit "Provider verification")**
- Checked on a real quick tunnel before any code: sockets work and survive a 10-minute idle, Cloudflare refuses a forged `CF-Connecting-IP` at its edge, the origin's `Host` is the public name, a `config.yaml` in `.cloudflared` would hijack routing (so Fyodor always passes `--config <empty file>`), four tabs × 100 pictures get 429s past 200 in flight. The owner accepted Cloudflare's "for testing and development" / "no uptime guarantee".

**The tunnel (`backend/app/tunnel/`, `launcher.py`, `api/share.py`)**
- `cloudflared` 2026.11.2 is downloaded on first use, pinned by version and SHA-256 (all five platforms, checked against the release notes and GitHub's digests), checked again before every launch, run with `--no-autoupdate`, metrics on loopback, as a child that dies with Fyodor on Windows (job object). Its hostname comes from the metrics `/quicktunnel` and must be a `*.trycloudflare.com` name.
- One uvicorn server, two sockets: the LAN port as before and a loopback tunnel port only cloudflared connects to. uvicorn's own proxy-header handling is off.
- `GET/POST/DELETE /api/games/{id}/share` (host window only): sharing needs a password, makes a 10-character invite code (kept for re-shares), starts the link; **Stop sharing** closes the remote players' sockets ("The host stopped sharing this table."), and the last unshare, closing a shared table or the link dying stops or reports it.

**What the tunnel port is (`api/deps.py`, `netguard.py`, `main.py`)**
- Never the host (cookie or room host token), never the LAN gate; client address from `CF-Connecting-IP`, IPv6 per /64; Host must be the invite name and Origin `https://` it; a frozen allowlist of 71 routes (everything else 404); only shared tables, joined by invite code only; `GET /api/games` is `[]`, codes hidden, `/api/health` trimmed to status and version for anyone not the host; request bodies 256 KB.

**Stage 1's "Stage 2 must" and two Stage 1 review findings**
- The host's own seat can't be removed and a left seat can't be claimed (SR1); large body allowances only for the host or a seat (NB1); spectator tokens capped at 32 per room; `__Host-fyodor_host` over https; `FYODOR_LEGACY_WS_TOKEN` deleted; `connect-src` names this host only; join passwords counted before hashing and hashed on their own pool; the Vite dev origins trusted only with `FYODOR_DEV_TOOLS=1` (`FYODOR_CORS_ORIGINS` defaults to none); an `X-Forwarded-For` entry with a port pinned by a test.

**Frontend**
- The invite panel in the lobby's Invite popover and in Host tools (password step, link with Copy, Stop sharing, Invite again), a "Shared over the internet" chip with a globe for everyone at a shared table, the LAN code chip hidden on the tunnel, the join asks for the password on the tunnel, and a card picture that got a 429 through the tunnel is retried once.

**The gate (audit "Stage gate")**
- ruff 10 and mypy 303 errors, the same as the base; frontend typecheck and 1633 tests pass; bandit's 4 findings on new lines (the `subprocess` use and an `assert`) and the open pip/npm development-tool advisories answered; the 13-point gate walked (one literal `except Exception` that re-raises, flagged); every "Stage 2 must" item with its test.
- Not done, one line each: the full backend run (the controller's, pending); the independent review (pending); the manual check through a real tunnel with a phone on mobile data and an iPhone, and Task 15's screenshots (the owner's, NOT DONE).

**Docs:** `docs/LAN_PLAY.md` "Inviting friends over the internet" (what to press, link plus password, Cloudflare sees the traffic, no uptime guarantee, Stop sharing and closing Fyodor end it, `FYODOR_ALLOW_NETWORK=0` turns it off) and the environment-variable changes; README's `FYODOR_CORS_ORIGINS` default corrected.

## INTERNET-PLAY STAGE 1: HARDENING BEFORE ANYTHING IS EXPOSED (2026-11-21)

Branch `internet-play-stage1` (not merged: the owner reads `docs/superpowers/specs/2026-11-21-stage1-audit.md` first). The design is `docs/superpowers/specs/2026-11-21-internet-play-design.md`; this is its Stage 1, the security work that has to exist before the tunnel of Stage 2 does. On a LAN night nothing new is asked of the host or the players. Card coverage and the rules engine are unchanged.

**Who is the host (`backend/app/hostauth.py`, `api/host.py`, `api/deps.py`)**
- Host-only actions no longer follow the peer address (behind a tunnel every remote player arrives from loopback). The host is the browser holding a random secret, new on every server start, compared with `hmac.compare_digest`.
- The launcher opens its window with `#host=...`; the page stores it in a cookie and removes it from the address. A browser pointed at the address by hand, on the host computer too, is a guest. A refusal says "Open Fyodor from its launcher on the host computer to use host tools."
- `client_address` is the one place that decides who is connecting: `X-Forwarded-For` counts only from `FYODOR_TRUSTED_PROXIES` (none by default).

**What a request or socket must pass (`netguard.py`, `main.py`, `api/games.py`)**
- A `Host` the server does not answer to is refused (400, DNS rebinding); a state-changing request that is cross-site, or whose `Origin` is not this server's own, is refused (403). The Origin must equal its own `scheme://host[:port]` form, nothing looser. `FYODOR_EXTRA_HOSTS` is validated at start.
- The game socket takes no token in its address: the first message carries it, within 5 seconds, and every failure closes 4403. Seat links keep the token after the `#`. A `?token=` in the address is ignored (the old `FYODOR_LEGACY_WS_TOKEN` switch is gone).
- Guess limits: five wrong codes or passwords per address per 15 minutes, 30 wrong passwords per room; a right secret is never refused. Passwords use PBKDF2 at 600,000 rounds, upgraded on next use.
- Sockets: four per seat, 24 per address, a ping every 25 seconds and a close after 90 silent ones, frames limited in bytes, a reclaimed seat's old sockets closed. Remembered action ids are per seat (migration 14).
- Responses: HSTS only over https (directly, or from a trusted proxy), `/docs`, `/redoc` and `/openapi.json` only with `FYODOR_DEV_TOOLS=1`, the host cookie `Secure` over https.
- Deck sources: `DeckSource.url` is empty or an http(s) address; a deck stored with another kind of url loads with the url dropped; the deck editor links only http(s) addresses.

**The gate (audit file)**
- Rendering and log audits (no player text reaches the page as HTML or a log line unclean), the 13-point review gate walked, `bandit`, `pip-audit` and `npm audit` results with every finding answered or listed as open, and the remaining risks.
- Not done, one line each:
  - the full backend test run: the controller's, result pending;
  - the independent review (`security-review` skill and a fresh reviewer): pending;
  - the two-device manual check, including a friend joining over a private network: the owner's, NOT DONE;
  - an unresolved intermittent failure of `tests/test_interim_views.py::test_a_long_chain_streams_interim_views_per_viewer_and_stays_one_action` on this branch (3 of at least 34 runs; 0 of 8 on a master checkout; cause unknown, may be a regression from the `hub.py` and socket changes): under investigation, not to merge until explained;
  - five development-tool dependency upgrades (`pip` in the environment, and `vite`, `source-map-js`, `vitest`, `@vitest/mocker` in `frontend/`) found by `pip-audit` and `npm audit`: open, not upgraded; the stale `# noqa: S104 - explicit opt-in for LAN play` comment in `launcher.py` (the launcher binds all interfaces by default): left as is.
- Known and unchanged by this batch: `ruff` reports 10 errors, every one also in master's 11 (same rule and file; master's extra one, in `app/services.py`, was fixed on this branch); `mypy` reports 303 errors in 15 files with the same messages as master, and the two files with errors that this branch touched (`app/api/games.py`, `app/multiplayer/hub.py`) have errors only on lines that predate the branch (`git blame`). Details in the audit file.

**Docs:** `docs/LAN_PLAY.md` explains the host's window, seat links, the limits a player can meet, a private network such as Tailscale for friends outside the LAN (port-forwarding is not recommended), and the four environment variables above.

## GAME-NIGHT GAP BATCH, THE POD'S DECKS AUDITED, BIG BOARDS, REPEAT, DICE (2026-11-02)

What the app still lacked for a real game night, built without taking anything away, then a deliberate audit of the pod's seven decks. Draft [PR #35](https://github.com/NeptunesSloth/Fyodor/pull/35), sections 19–29. Card coverage is unchanged: **32,068 FULL / 0 PARTIAL**.

**A correction first.** The first report on the pod's six other decks said "no engine problems" after 12 bot games. That was wrong: those games stopped after about four turns a seat, and no deck reached its plan. Disa the Restless's core combo was broken the whole time. Since then:
- every deck was audited deliberately: its plan and 10–15 key interactions were played on purpose against the real card data;
- the bot's report says what each deck actually did (commander cast, lands, the spells and abilities it used), so a clean run can't hide a deck that never got going.

**The pod's decks (`tests/fixtures/soak_decks/`, tests `tests/test_rules_pod_*.py`)**
- **Disa the Restless (fixed):**
  - Maskwood Nexus or Conspiracy (naming Lhurgoyf) makes every creature card you own a Lhurgoyf outside the battlefield. Disa's trigger read printed types, so Entomb, Buried Alive and Tortured Existence never put anything onto the battlefield.
  - A card put into a graveyard, exile or a library is now checked as it is right after the event (603.10; `triggers._card_in`).
- **Audit fixes:**
  - Hierophant Bio-Titan's counter-paid cost was never offered.
  - Solemnity with Thought Lash crashed (cumulative upkeep paid zero times, 702.24a).
  - Fierce Guardianship was offered as a free cast with nothing to counter.
  - Prompts read "Replace_vat_pool?", "Return_choice?", "Move_counters?" and "Remove_counters?".
- **Checked and correct (about 150 interactions):**
  - Atraxa's proliferate with Tekuthal and the counter doublers;
  - Zedruu's gifts and their drawbacks; Augustin's stacked costs and taxes;
  - Ian Malcolm's cross-player casting; Kiora's free spells;
  - Adrix and Nev with the other doublers (616.1).
- **Long bot run:** 7 two-player games, 195 turns, 3,668 actions, about 15 turns a seat. Every deck played its plan; for example, Disa used Mimic Vat 10× and Tortured Existence 8×, and Zedruu used its ability 8×. It found:
  - **a privacy leak (fixed):** a token's "created by" link held its source's card id. After Mischievous Mystic went back to its owner's hand, the other players could pick it out. Now the id shows only while the source is visible.
  - **bot-only limits:** the bot doesn't put mana in its pool before Selvala, and it attacks into taxes it can't pay. The server refused both correctly.
- **Log and prompt fixes:**
  - "gave Menace Menace";
  - "except by Serpent Octopus Leviathan Krakens";
  - two same-source triggers both labelled "Craw Wurm";
  - Mizzix's payment logged twice.

**New at the table**
- **Repeat** (`RepeatPanel.tsx`; server `engine.repeat_sequence`):
  - do a combo once, then Repeat… ×1–500 or until N mana or tokens, or a player is at N life;
  - each repeat replays the answers you gave and stops, with a reason, at anything new, random or illegal;
  - one undo; only you see your action list.
- **Dice rebuild** (`table3d/dice*.ts`, `DicePanel.tsx`, `diceSound.ts`):
  - the 3D table's dice weren't visible (a throw ran on wall time, it overshot onto the other mat, and the dice were small);
  - now real rounded dice (d4–d20, d100, a coin) with standard numbering. The server's number lands on top by the die's own symmetry, and the throw is seeded so every screen sees the same one;
  - synthesised clacks; result chips and summaries; a ring on a natural 20 or 1;
  - a roll panel (Shift+R); the same dice over the 2D table; four looks in Settings;
  - **Barbarian Class / Pixie Guide:** the ignored die is shown struck through and isn't counted. The log reads "rolled a d20 and one extra die (Barbarian Class): 15; ignored 6" (`DiceRollLog.ignored`).
- **Dice & toys in the eliminated-player hub:** a local dice tray, a just-for-fun random player picker and a tally. Nothing reaches the live game.
- Earlier in the batch:
  - token stacks (×N, split and stack; the engine works on separate tokens);
  - undo enforced and requested (**behaviour change:** at LAN tables, undoing a draw, look, reveal, search, shuffle or roll asks the table under every setting);
  - engine results confirmed in one click (104.4a draws);
  - View final board; host seating; spectator extras (live corner, damage sandbox, predictions, next-game deck, reactions switch);
  - the public choice wheel; commander damage at a glance; attachment lines; focus keys; 2D panels in full view.

**Big boards** (Adrix and Nev with Scute Swarms, one land drop, on a loaded 4-core machine, so ±20%):
- **Round 1** (card data cache, trigger batches that never refuse, two read passes): 20 swarms went from 17 s to 8.7 s, and 400+ triggers no longer refuse the action.
- **Round 2** (Strict Proctor check and the refreshes in read passes, kept passes across log lines, per-pass attachment and effect indexes):

  | Swarms | Land drop | Resolve |
  |---|---|---|
  | 20 | 4.5 s → 2.5 s | — |
  | 40 | 15 s → 8.5 s | — |
  | 80 | 37 s → 14 s | 21 s → 10 s |

- 13 seeded soak games give identical results before and after.
- **Limit:** the rules state is serialised for comparison about 35 times per trigger, and each table action ends the read pass.

**Internal**
- Wave 110 fold-in (`app/rules/hooks.py`).
- **CI:** quick per push, the full card suite by hand. **Downloadable app:** Windows by default.
- Two flaky tests fixed:
  - browser tests took "the first two decks" from a list ordered to the second;
  - the undo-request recorder bypassed the server's random source, so pinned random picks didn't reach the engine.

Tests on `5f19e8ea`:
- **Backend: 39,921 collected; 39,916 passed, 0 failed, 4 skipped, 1 xfailed** (`pytest -n 4`, eight shards, full card database; the one failure on the way, a test whose resolve wrapper clashed with the undo request's recorder, was fixed and its file rerun). Ruff and `mypy app` clean.
- **Frontend:** typecheck, 333 vitest tests. **Playwright:** 38 passed, 0 failed, 13 skipped (screenshot specs that need `SHOT_DIR`). CI (quick backend, frontend, Playwright) green on the PR head.

Open items:
- **Star Trek release (2026-11-13):** run `scripts/update-cards.sh` and `tools.rules_research.update`/`diff`, recheck the wave 111 cards, recount. 33 PARTIAL cards wait for the CR update or rulings.
- **Ian Malcolm at the table:** cards he exiles sit in each owner's own exile pile with no castable marker. A badge, highlights and a "castable from exile" row were proposed, not built.
- **Bigger boards:** cheaper state comparison, and a derivation cache that survives actions.
- **Dice:** a 12-die throw has a one-time hitch (a Web Worker would remove it); d4 numbers are small at seat distance; plaques can cover dice near a mat edge.
- **A real game night on hardware:** the bots aren't the network or the GPUs.
- Not built: Spectator Points; the pod session's elimination order in Pod stats; a Game Log link and Deck Lab compare in the hub.

## WAVES 111 AND 111R — STAR TREK CARDS (2026-11-01)

**Star Trek (`trk`, `trc`, released 2026-11-13): 423 FULL / 33 PARTIAL of 456 new cards**, on Scryfall's pre-release Oracle text of 2026-10-30. They aren't Commander-legal yet, so they aren't in the main count. The main count, recounted on `539a03ef`, is unchanged: **32,068 FULL / 0 PARTIAL**, commanders 3,502 / 3,502, 0 unrecognized clauses. Draft [PR #35](https://github.com/NeptunesSloth/Fyodor/pull/35), section 17.

- **Wave 111** (agents A–G, `app/rules/wave111{a..g}_*.py`, tests `tests/test_rules_wave111*`): 156 of the 162 cards that use existing rules, including the three Battlefront cards (an ability word, 207.2c).
- **Wave 111R** promoted the 6 first-refused cards with engine features:
  - Kira Nerys, Firebrand (`wave111r3_enter.py`): enters tapped and attacking.
  - Nog, Ambitious Cadet and Q, Stacking the Deck (`wave111r1_grants.py`): granted static abilities and exile-activated abilities.
  - Queen's Diamond and Kai Winn, Faithless Leader (`wave111r2_mana.py`): commander-only mana, and activations of a source in any zone.
  - Hugh, First of Many (`wave111r3_replicate.py`): replicate that a permanent grants.
- **New table menus** (`rulesMenu.ts`): activated abilities of a card in exile, and "Cast with replicate" for granted replicate (`hints.replicate111r3`).
- **Shared changes:**
  - `CREATURE_TYPES` uses straight apostrophes (C'tan, Jem'Hadar, …), as card type lines do. Changelings gain the new types.
  - Short names and Planet tokens.
- **Reviews:** two independent reviews fixed 5 bugs. No other existing card's parse changed.
- **Spirit Guide fix** (`casting.activate_ability` and `_mana_while_paying`, tests `test_rules_spirit_guide_limits.py`):
  - A Spirit Guide's mana ability, activated from the hand, now obeys Phyrexian Revoker while its owner is paying for a spell (602.5).
  - With priority, Pithing Needle and split second no longer stop it (605.1a, 702.61b).

Still PARTIAL (33):
- 27 use mechanics CR 2026-09-25 doesn't define: beam me up (11), face a dilemma (9) and assimilate (7). They wait for the CR update.
- 6 wait for a ruling (`docs/research/wave111{d,e,f}-refused.md`): All Good Things..., Chief Montgomery Scott, Commander Spock, The Guardian of Forever, The Holodeck, and Marooned (which needs beam up).

**On release day:**
1. Run `scripts/update-cards.sh` and `tools.rules_research.update`/`diff`.
2. Recheck the wave 111 cards' Oracle text, creature types and short names against the released data.
3. Recount.

Tests on `539a03ef`:
- **Backend: 39,610 collected; 39,605 passed, 0 failed, 4 skipped, 1 xfailed** (`pytest -n 4`, eight shards, full card database). Ruff and `mypy app` clean.
- **Frontend:** typecheck, 154 vitest tests.
- **Playwright:** 33 passed, 6 skipped.
- The Spirit Guide fix came later, with its own tests and the related mana, activation-limit and split-second test files.

## PR #35 FINISH — COMMANDER-ONLY, ALL CARDS FULL, FULL SUITES GREEN (2026-11-01)

**32,068 FULL / 0 PARTIAL** of 32,068 Commander-legal cards; possible commanders **3,502 / 3,502**. Recounted with `python -m tools.commander_coverage` on `4c3a5ecd` (Scryfall `default_cards` 2026-10-30, CR 2026-09-25): 113,151 ability features, all automated, 0 unrecognized clauses. The 11 cards wave 110 left PARTIAL were finished by the wave 110J commits (each checked with `tools.card_check`). Draft [PR #35](https://github.com/NeptunesSloth/Fyodor/pull/35).

Tests on `801c0fc6`, with the full card database at `data/cards.sqlite`:
- **Backend: 39,056 collected; 39,051 passed, 0 failed, 4 skipped, 1 xfailed** (`pytest -n 4`, in eight file-ordered shards: one run here can't exceed two hours). Ruff and `mypy app` clean.
- **Frontend:** typecheck, 151 vitest tests. **Playwright:** 33 passed, 6 skipped (screenshot specs that need `SHOT_DIR`), on `5f42554a`.
- Fixed on the way: five mana test files (and `test_bloomsage_full`, which read an absolute path from one machine) needed `data/cards.sqlite` and failed without it; they now skip when it is missing, like `test_rules_review_core`.

Decisions made in this PR (by the user):
- **Commander only.** Constructed and Sandbox are gone from the New game form, lobby settings, deck importer and deck editor, and from the server (`GameState.format`, lobby and deck formats are `"commander"`). A saved Constructed or Sandbox game is refused with a clear reason; app DB migration 8 turns stored Constructed/Sandbox decks into Commander decks (cards kept), and decks sent with those formats open as Commander decks.
- **Private diagnostics** leave out the state of a LAN game still being played (other players' hands), until its result is recorded.
- **Moxfield links** are not fetched (no public API); the table importer says to paste Moxfield's text export instead. Archidekt links are fetched.

Open items:
- **Star Trek (`trk`, `trc`, released 2026-11-13):** 456 new cards, not yet legal so not in the count above. 267 are FULL already; 189 PARTIAL (83 of the 168 possible commanders). 160 of those use existing rules; 29 use mechanics the CR 2026-09-25 doesn't define yet (beam me up 11, face a dilemma 8, assimilate 7, Battlefront 3) and wait for the CR update. After release and a card DB update the recount will show these.
- GitHub Actions jobs get no runner (they fail in about a second without running), so CI gives no signal. A repository or account setting.
- Wave 110 fold-in pass: partly done (`exact_ability.build` shares the table tail; Clara Oswald's pregame color folded in). The wave-module registry and helper dedupe remain; internal only.
- The wave 110 UI follow-ups (library-top actions, Channel, Chorus, Leonin Arbiter's label) are done (`23f14465`).

## WAVE 110 — CARD AUTOMATION NEAR-COMPLETE

**32,057 FULL / 11 PARTIAL** of 32,068 Commander-legal cards (possible commanders: 3,497 / 3,502), from `tools.commander_coverage` on `aaf0cf99`. Draft [PR #25](https://github.com/NeptunesSloth/Fyodor/pull/25).

The 11 PARTIAL cards are refused because no Comprehensive Rules text or official ruling settles them (reasons in `docs/research/wave110*-refused.md`): Reed Richards, Smartest Man; Captain America, First Avenger; Magar of the Magic Strings; Titania's Song; Ertai's Meddling; Parnesse, the Subtle Brush; Quicksilver Elemental; Grell Philosopher; Fabrication Foundry; Spinneret and Spiderling; Contractual Safeguard.

How wave 110 ran: 10 local agents (wave110a-j) plus 5 cloud workers (wave110k-o) on exact-wording hooks in `app/rules/wave110*_*.py`, 4 merge rounds with duplicate removal, a Scryfall rulings sweep that unblocked ~36 refused cards, and a 903.9b audit (7 commander-move bugs fixed, `replacements.MOVERS_903_9B`). Process: `.claude/skills/fyodor-card-playbook/SKILL.md`; triage tools `tools.card_check` and `tools.gap_rank --set/--since`.

Open items:
- Full backend suite on `aaf0cf99` not yet confirmed green (sharded cloud run in progress; `wave110fix` branch fixed ~60 older failures). GitHub Actions jobs fail without a runner, so CI gives no signal.
- Fold-in pass: plan in the wave 110 lead notes (dedupe shared helpers, one `exact_ability.build` for the ~300 `_BUILD`/`_AS` rewrites, a wave-module registry, one draft-only module, one pregame commander color).
- UI follow-ups: no client menu for library-top actions (Fblthp plot, Xanathar, Temporal Aperture), player-level abilities (Channel), `hints.chorus` (Chorus of the Conclave); Leonin Arbiter reuses the "End the effect" label.
- Next project after the engine: 3D model overhaul (fyodor-ui-design + threejs skills).

## POST-PR21 BATCH004 VERIFIED — CONTINUING

**30,824 FULL / 1,244 PARTIAL**; **100/1000 new completions verified**, 900 remain. [PR22](https://github.com/NeptunesSloth/Fyodor/pull/22), [evidence](research/after-pr21-batch004-evidence.md). Native173, related53, core54, full mypy963, Ruff and exact catalog/definition diff pass on frozen source. Six agents continue; inherited PR21 work excluded. FULL is coverage classification.

## POST-PR21 BATCH003 VERIFIED — CONTINUING

**30,781 FULL / 1,287 PARTIAL**; **57/1000 new completions verified**, 943 remain. [PR22](https://github.com/NeptunesSloth/Fyodor/pull/22), [evidence](research/after-pr21-batch003-evidence.md). Native131, related86, core54, full mypy955, Ruff and exact catalog/definition diff pass on frozen source. Six agents continue; inherited PR21 work excluded. FULL is coverage classification.

## POST-PR21 BATCH002 VERIFIED — CONTINUING

**30,750 FULL / 1,318 PARTIAL**; **26/1000 new completions verified**, 974 remain. [PR22](https://github.com/NeptunesSloth/Fyodor/pull/22), [evidence](research/after-pr21-batch002-evidence.md). Native89, related43, core54, full mypy947, Ruff and exact catalog/definition diff pass on frozen source. Six agents continue; inherited PR21 work excluded. FULL is coverage classification.

## POST-PR21 BATCH001 VERIFIED — CONTINUING

**30,734 FULL / 1,334 PARTIAL**; **10/1000 new completions verified**, 990 remain. [PR22](https://github.com/NeptunesSloth/Fyodor/pull/22), [evidence](research/after-pr21-batch001-evidence.md). Native62, related38, core54, full mypy944, Ruff and exact catalog/definition diff pass on frozen source. Six agents continue; inherited PR21 work excluded. FULL is coverage classification.

New work continues from merged [PR21](https://github.com/NeptunesSloth/Fyodor/pull/21) in [draft PR22](https://github.com/NeptunesSloth/Fyodor/pull/22). Six agents are active; the new request is1000 additional completions beyond PR21.

## POST-PR21 BASELINE VERIFIED — ACTIVE

**30,724 FULL /1,344 PARTIAL**,32,068 Commander-legal cards. **0/1000 new completions verified.** Inherited PR21 work is excluded. FULL is engine coverage classification. Baseline941-module full typing/Ruff and54 core checks pass.

[Progress](research/after-pr21-progress.md), [baseline record](research/after-pr21-baseline.json), [source hashes](research/after-pr21-baseline-source-hashes.json), [logs](research/after-pr21-baseline-validation). Older checkpoint sections below are historical.

Current-work wrap-up is saved in [PR #20](https://github.com/NeptunesSloth/Fyodor/pull/20). The six agents reached their usage limit; no automatic assignments remain active.

## CHECKPOINT67 VERIFIED — WRAP-UP

Latest catalog: **29,945 FULL / 2,123 PARTIAL**. **11 exact additions**, zero prior FULL regressions or missing/unexpected promotions. **483 of 1,500 additional completions verified; 1,017 remain toward the target.** FULL is engine coverage classification; all cards are not complete.

[Evidence](research/resumed-checkpoint67-integrations.md), [coverage](research/checkpoint67-coverage.json), [925-module hashes](research/checkpoint67-source-hashes.json), [logs](research/checkpoint67-validation), [held-work record](research/automation-current-work-wrap-up.md). Native110, related91, core54, full mypy925 and Ruff pass on the same immutable source. No fresh whole-suite claim.

## CHECKPOINT66 VERIFIED — CONTINUING

Latest catalog: **29,934 FULL /2,134 PARTIAL**. **20 exact Commander additions** (17 primary +3 reviewed shared assembly corrections), zero prior FULL regressions or missing/unexpected promotions. **472 of1,500 additional completions verified;1,028 remain.** FULL is engine coverage classification.

[Evidence](research/resumed-checkpoint66-integrations.md), [coverage](research/checkpoint66-coverage.json), [919-module hashes](research/checkpoint66-source-hashes.json), [logs](research/checkpoint66-validation). Native148 plus8 unique collateral checks on identical source, related152, core54, full mypy919 and Ruff pass. Later work remains uncounted.

## CHECKPOINT65 VERIFIED — CONTINUING

Latest catalog: **29,914 FULL / 2,154 PARTIAL**. **26 exact Commander additions**, zero prior FULL regressions or unexpected/missing promotions. Four further tested digital implementations are outside the Commander catalog. **452 of1,500 additional completions verified;1,048 remain.** FULL is engine coverage classification.

[Evidence](research/resumed-checkpoint65-integrations.md), [coverage](research/checkpoint65-coverage.json), [912-module hashes](research/checkpoint65-source-hashes.json), [logs](research/checkpoint65-validation). Native143, related150, core54, full mypy912 and Ruff pass on the same immutable source. The next17 candidates remain uncounted.

## CHECKPOINT64 VERIFIED — CONTINUING

Latest catalog: **29,888 FULL / 2,180 PARTIAL**. **21 exact additions**, zero prior FULL regressions or unexpected/missing promotions. **426 of 1,500 additional completions verified; 1,074 remain.** FULL is engine coverage classification.

[Evidence](research/resumed-checkpoint64-integrations.md), [coverage](research/checkpoint64-coverage.json), [904-module hashes](research/checkpoint64-source-hashes.json), [logs](research/checkpoint64-validation). Native165, related155, core54, full mypy904 and Ruff pass on the same immutable source. Next 30 candidates remain uncounted until integrated and validated.

## CHECKPOINT63 VERIFIED — CONTINUING

Latest catalog: **29,867 FULL /2,201 PARTIAL**. **27 exact additions**, zero prior FULL regressions or unexpected/missing promotions. **405 of1,500 additional completions verified;1,095 remain.** FULL is coverage classification.

[Evidence](research/resumed-checkpoint63-integrations.md), [coverage](research/checkpoint63-coverage.json), [final893-module hashes](research/checkpoint63-source-hashes.json), [logs](research/checkpoint63-validation). Native219 across196 integration passes plus23 Martyrs after a corrected fixture filename; final Archive24/core54/mypy893/Ruff pass. Earlier329+106 regressions predate the narrow final runtime history repair; source provenance is explicit. Next21-card checkpoint64 is frozen separately and unadmitted.

## CHECKPOINT62 VERIFIED — CONTINUING

Latest catalog: **29,840 FULL /2,228 PARTIAL**. **20 exact expected additions** from checkpoint61; zero prior FULL regressions, missing/unexpected promotions. Metadata and card names match. **378 of1,500 additional completions verified;1,122 remain.** FULL is engine coverage classification.

[Coverage](research/checkpoint62-coverage.json), [885-module hashes](research/checkpoint62-source-hashes.json), [integration evidence](research/resumed-checkpoint62-integrations.md), [logs](research/checkpoint62-validation). Frozen source passes167 native,145 timing,67 collection/outside-game and54 core checks, full mypy885 and Ruff. No fresh full-suite claim. Workers continue subsequent groups automatically.

## CHECKPOINT61 VERIFIED — CONTINUING

Latest full catalog: **29,820 FULL /2,248 PARTIAL**. **12 exact expected promotions** from checkpoint60; zero prior FULL regressions, missing/unexpected promotions. Metadata and card names match. **358 of1,500 additional completions verified;1,142 remain.** FULL is engine coverage classification.

[Coverage](research/checkpoint61-coverage.json), [874-module hashes](research/checkpoint61-source-hashes.json), [integration evidence](research/resumed-checkpoint61-integrations.md) and [final logs](research/checkpoint61-validation). Repaired frozen source passes132 native,145 related and54 core tests, full mypy874 and Ruff. Initial incomplete integration was rejected before admission. No fresh full-suite claim. Six agents continue automatically.

## CHECKPOINT60 VERIFIED — CONTINUING

Latest full catalog classification: **29,808 FULL /2,260 PARTIAL**, among32,068 Commander-legal cards. **19 exact expected promotions** from checkpoint59; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **346 of1,500 additional completions verified;1,154 remain.** FULL is the engine coverage classification.

Evidence: [coverage](research/checkpoint60-coverage.json), [868-module hashes](research/checkpoint60-source-hashes.json), [integration details](research/resumed-checkpoint60-integrations.md) and [validation logs](research/checkpoint60-validation). Frozen source passes full mypy868, configured Ruff,54 core tests,203 native card checks,141 casting regressions,93 frontend tests and frontend typing. No fresh full-suite claim. Six agents continue next groups automatically; subsequent candidates remain uncounted.

## CHECKPOINT59 VERIFIED — CONTINUING

Latest full catalog classification: **29,789 FULL /2,279 PARTIAL**, among32,068 Commander-legal cards. **42 exact expected promotions** from checkpoint58; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **327 of1,500 additional completions verified;1,173 remain.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [coverage](research/checkpoint59-coverage.json), [857-module hashes](research/checkpoint59-source-hashes.json) and [integration details](research/resumed-checkpoint59-integrations.md). Final frozen source passes full mypy857, configured Ruff,54 core checks,166 native card checks and141 casting/flashback regressions. Earlier per-stream and fresh-process checks are retained; no fresh full-suite claim.

The initial25-card candidate was superseded before admission after a real Falco/Bio-Titan additional-counter failure. The final shared repair verifies original disjoint counters across payment components and saved choices. Generic mill replacement sequencing and selected flashback-X behavior are also repaired. Six agents continue next groups automatically; later research is excluded from these totals.

## CHECKPOINT58 VERIFIED — CONTINUING

Latest full catalog classification: **29,747 FULL / 2,321 PARTIAL**, among 32,068 Commander-legal cards. **32 exact expected promotions** from checkpoint57; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **285 of 1,500 additional completions verified; 1,215 remain toward the target.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [checkpoint58-coverage.json](research/checkpoint58-coverage.json) and [839-module source hashes](research/checkpoint58-source-hashes.json). Original frozen source passes full mypy839, configured Ruff and 54 core engine/history/privacy tests. Root production runs pass 212 checks across seven native integration files and the repaired existing Ruxa case. Per-stream related checks overlap; no fresh full-suite result is claimed.

The32 cover nonzero kicker X and original-object damage (2), optional library/graveyard continuations (5), text-changing effects excluding Swirl (10), top-library permissions excluding Falco (4), conditional counter effects (4), unblocked combat (3), and target-dependent activation/spell costs (4). Native checks cover actual costs, illegal/changed targets, replacements, source reincarnations, private views, copied abilities and fresh-process saves.

Existing impending counter/type cache behavior and stale replicate/Ruxa regression expectations are repaired without additional card counts. Offline saved-library/collection/outside-game31 checks pass; test-only scheduler11 checks pass after correcting its import-order registration. Six agents continue next groups automatically. Swirl, Falco cost ordering, Chants putter provenance and later research remain held or uncounted. See [integration evidence](research/resumed-checkpoint58-integrations.md).

## CHECKPOINT57 VERIFIED — WORK RESUMED

Latest full catalog classification: **29,715 FULL / 2,353 PARTIAL**, among32,068 Commander-legal cards. **13 exact expected promotions** from checkpoint56; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **253 of1,500 additional completions verified;1,247 remain toward the target.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [checkpoint57-coverage.json](research/checkpoint57-coverage.json) and [830-module source hashes](research/checkpoint57-source-hashes.json). Original frozen source passes full mypy830, configured Ruff and54 core engine/history/privacy tests. The13 comprise7 static casting-permission cards,3 conditional kicker target/mode cards and3 first-event receipt cards. Every admission has closed native whole-card, negative, saved-game and relevant regression evidence. Unknown legacy history uses explicit native handling rather than invented first events. Additional costs, bound Aluren timing, genuine investigate actions and zero-mode payment continuations are exercised.

Hojo's trustworthy fresh-turn1 marker repair and existing Abundance/Ruin zero-mode quality repairs are included without extra card counts. The user requested a wrap-up and PR. Six workers have been asked to stop implementation and preserve uninstalled text-change, entry-putter, optional-payment, top-library, kicker and combat proposals as research. These proposals are uncounted; all remaining automation and the 1,500-card target remain unfinished.

## CHECKPOINT56 VERIFIED — CONTINUING

Latest full catalog classification: **29,702 FULL / 2,366 PARTIAL**, among 32,068 Commander-legal cards. **14 reviewed promotions** from checkpoint55; zero prior FULL regressions, unreviewed or missing promotions. Database metadata and card names match. **240 of 1,500 additional completions verified; 1,260 remain toward the target.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [checkpoint56-coverage.json](research/checkpoint56-coverage.json) and [827-module source hashes](research/checkpoint56-source-hashes.json). Original frozen source passes full mypy827, configured Ruff and 54 core engine/history/privacy tests. The14 comprise10 graveyard-return cards and4 conditional kicker effects. Three additional recursive-either trigger candidates were held until their dedicated22 native checks, including3 genuine cold saves, passed; the original11 expected set and additional review remain documented. All admitted cards have closed whole-card, negative, multiplayer, saved-game and relevant regression evidence.

Current review is PR19; work is continuously pushed. Six workers continue conditional target/mode rules, optional payment continuations, first-event receipts, entry putter provenance, static free casting and text changes. The already admitted Hojo now has a separate fresh-turn1 constructor-marker repair with4 native/legacy/cold checks passing; it is not another promotion and follows this frozen source. Later source changes remain outside these totals until another audit. All remaining automation and the1,500-card target remain unfinished.

## CHECKPOINT55 VERIFIED — CONTINUING

Latest full catalog classification: **29,688 FULL / 2,380 PARTIAL**, among 32,068 Commander-legal cards. **12 exact expected promotions** from checkpoint54; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **226 of 1,500 additional completions verified; 1,274 remain toward the target.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [checkpoint55-coverage.json](research/checkpoint55-coverage.json) and [825-module source hashes](research/checkpoint55-source-hashes.json). Original frozen source passes full mypy825, configured Ruff and 54 core engine/history/privacy tests. The 12 cover targeting source provenance, first qualifying activation costs, player-selected counter/tap instructions and immediate casting pools. Admissions have closed native whole-card, negative, multiplayer, saved-game and relevant regression proofs, including original stack-face type, owner/controller distinctions and uncounterable spell behavior.

Current continuation review is PR19; branch work is pushed. Six agents continue graveyard returns, conditional kicked effects, first-event history, entry putters, static casting permissions and text-changing semantics. Later changes remain outside these totals until another audit. All remaining automation and the 1,500-card target remain unfinished.

## CHECKPOINT54 VERIFIED — CONTINUING

Latest full catalog classification: **29,676 FULL / 2,392 PARTIAL**, among 32,068 Commander-legal cards. **15 exact expected promotions** from checkpoint53; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **214 of 1,500 additional completions verified; 1,286 remain toward the target.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [checkpoint54-coverage.json](research/checkpoint54-coverage.json) and [822-module source hashes](research/checkpoint54-source-hashes.json). Frozen inventory source passes configured Ruff and 54 core engine/history/privacy tests. Full mypy822 passes on a separate copy with one explicit actor-type guard correction in an unregistered research leaf; the original error, exact correction and scope are recorded in the coverage evidence. The 15 cover saddle designation and contributors, copied exile packets, graveyard keyword grants, committed entry receipts, counter instructions and combat restrictions. Every admission has closed native whole-card, negative, saved-game and relevant regression proofs.

A stale Shizuko test now checks visible mana, actual payment and turn expiry, passing against live and checkpoint53 engines; no engine change or promotion. Six agents continue larger casting, graveyard-return, counter-choice and text-changing families while root reviews, integrates and saves work in PR19. All remaining automation and the 1,500-card target remain unfinished. Sections below retain historical notes.

## CHECKPOINT53 VERIFIED — CONTINUING

Latest full catalog classification: **29,661 FULL / 2,407 PARTIAL**, among 32,068 Commander-legal cards. **18 exact expected promotions** from checkpoint52; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **199 of 1,500 additional completions verified; 1,301 remain toward the target.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [checkpoint53-coverage.json](research/checkpoint53-coverage.json) and [815-module source hashes](research/checkpoint53-source-hashes.json). Frozen `/tmp/fyodor-catalog53-resume-snapshot`: full app/tools mypy PASS, configured Ruff PASS, 54 core engine/history/privacy tests PASS. The 18 cover hybrid power-up, granted foretell costs and privacy, manifest Auras, upkeep comparisons, source-controller damage history, optional counter payments and attack restrictions. Each stream has closed focused native whole-card, negative, fresh-process and scoped related/type proofs.

Later production changes remain outside these totals until the next frozen audit. Six agents continue automatic disjoint queues; root reviews, integrates and preserves work in PR18. Larger shared text-changing, casting, counter and return-receipt families are being prioritized. The 1,500-card target and all remaining card automation are unfinished. Sections below retain historical notes.

## CHECKPOINT52 VERIFIED — CONTINUING

Latest full catalog classification: **29,643 FULL / 2,425 PARTIAL**, among 32,068 Commander-legal cards. **33 exact expected promotions** from checkpoint51; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **181 of 1,500 additional completions verified; 1,319 remain toward the target.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [checkpoint52-coverage.json](research/checkpoint52-coverage.json) and [807-module source hashes](research/checkpoint52-source-hashes.json). Frozen `/tmp/fyodor-catalog52-resume-snapshot`: full app/tools mypy PASS, configured Ruff PASS, 54 core engine/history/privacy tests PASS. The 33 cover attacker reselection, counter choices and casting costs, controller history, alternative payments, dynamic blitz/emerge, damage/exile effects, attack requirements and reflexive mill/token receipts. Each stream has closed focused native whole-card, negative, fresh-process and scoped related/type proofs. Incinerator's earlier 129-case background regression run also completed PASS.

Later production changes remain outside these totals until the next frozen audit. Six agents continue automatic disjoint queues; root reviews, integrates and preserves work in PR18. The 1,500-card target and all remaining card automation are unfinished. Sections below retain historical notes.

## CHECKPOINT51 VERIFIED — CONTINUING

Latest full catalog classification: **29,610 FULL / 2,458 PARTIAL**, among 32,068 Commander-legal cards. **39 exact expected promotions** from checkpoint50; zero prior FULL regressions, unexpected or missing promotions. Database metadata and card names match. **148 of 1,500 additional completions verified; 1,352 remain toward the target.** FULL is the engine coverage classification, not a guarantee of every interaction.

Evidence: [checkpoint51-coverage.json](research/checkpoint51-coverage.json) and [799-module source hashes](research/checkpoint51-source-hashes.json). Frozen snapshot `/tmp/fyodor-catalog51-resume-snapshot`: full app/tools mypy PASS, configured Ruff PASS, 54 core engine/history/privacy tests PASS. The 39 comprise eight trigger cards, nine mana/cost cards, eight counter cards, four exile/damage cards, seven hand/library/graveyard cards and three combat cards. Each has focused native whole-card, negative and cold-process evidence. Incinerator's 12 focused native cases passed; its broader 129-case regression run subsequently passed. The exact scoped-admission review is recorded in the coverage evidence.

Later production changes remain outside these totals until the next frozen audit. Six agents continue disjoint automatic queues; root reviews shared kernels, integrates and saves work in PR18. Neither the 1,500-card target nor all remaining card automation is complete. Sections below retain historical checkpoint notes.

## CHECKPOINT50 VERIFIED — CONTINUING TOWARD 1,500

Latest full catalog classification: **29,571 FULL / 2,497 PARTIAL**, 32,068 Commander-legal cards. **105 exact expected promotions** from checkpoint49, zero prior FULL regressions, unexpected or missing promotions; identical database metadata and card-name set. **109 of 1,500 additional completions verified; 1,391 remain toward the target.** FULL is the engine's coverage classification, not a guarantee of every interaction.

Durable exact diff: [checkpoint50-coverage.json](research/checkpoint50-coverage.json). Frozen 781 parsed modules `/tmp/fyodor-catalog50-resume-snapshot`, hashes `/tmp/fyodor-catalog50-resume-source-hashes.json`; native inventory `/tmp/fyodor-fiftieth-resume-inventory.json`. Full snapshot mypy 781 and core 54 PASS. Snapshot Ruff found one staged-leaf import-order issue; live correction and live app/tools Ruff PASS. Later reviewed source changes remain outside these totals until the next audit.

The 105 comprise 72 trigger-stream cards (including independently reviewed Moss-Pit Skeleton), 3 earlier counter cards, 3 conditional-effect cards, 5 mana cards, 4 earlier exile cards, 10 blink cards plus Research//Development, 2 phase-casting cards, and 5 library-placement cards. Exact names and zero-regression evidence are in the durable diff. All admitted streams have adapter-free native whole-card, negative and cold-process proofs; per-stream related counts overlap.

Post-snapshot performance: bounded 8,192-entry LRU for pure self_text normalization, with no table-state dependency. 32 complete inventory records were identical before/after; measured CPU 0.941s to 0.717s in that sample, normalization computations 3,525 to 81. Existing parser/thread 38 and scoped scripts types 1 PASS. Historical Asmodeus manual-coverage expectation corrected; actual linked draw/exile/return regression plus remaining manual case 2 PASS. These are not additional card promotions.

Continue automatically. Current later production/staging includes artifact activation-cost tracking, counter-copy packets, private hand-to-library choices, Coax, delegated target choice, further triggers and static/combat rules. Six workers continue disjoint groups while root reviews and integrates. User status questions do not cancel this task. The 1,500 target and remaining automation are unfinished.

Latest live integration check: 54 core engine/history/privacy tests PASS and app/tools Ruff PASS. Work saved in PR18 at `5c6a2e74`; subsequent batch closures continue. The sections below retain historical checkpoint notes.

## BATCH50 ACTIVE — AUTOMATIC CONTINUATION

Standing instruction: keep working toward at least1,500 additional completed cards, automatically assigning the next largest coherent groups without waiting for another continue. Progress/status questions do not cancel this work. Six agents are assigned to continuous trigger, counter, mana/cost, exile, library and static/combat work; root reviews concrete shared patches and integrates results.

Checkpoint49 remains the latest audited total: **29,466 FULL /2,602 PARTIAL**. Subsequent production manifests currently contain at least85 additional distinct candidates, with more reviewed batches closing; these are not added to the catalog total until the exact frozen diff closes. Moss-Pit Skeleton independently reviewed and added to the trigger manifest after a stale staged-document discrepancy was resolved.

Current audit snapshot: `/tmp/fyodor-catalog50-resume-snapshot`,781 parsed app/tools modules, exact hashes `/tmp/fyodor-catalog50-resume-source-hashes.json`. Full snapshot mypy781PASS; core54PASS. Snapshot Ruff found one import-order issue in an unimported staged counter leaf; corrected in live source. Full native inventory is running against the immutable snapshot. Later source changes are next-batch candidates.

This checkpoint preserves accumulated production work and uninstalled research/tests in draft PR18. Staged-only leaves and proposal files remain uncounted. The accumulated PR has not received a fresh full-suite run; focused whole-card, negative, fresh-process and related proof logs/manifests distinguish tested production from held staging. Do not mark the1,500-card target or all cards complete.

## CHECKPOINT49 VERIFIED — 1,500-CARD TARGET CONTINUES

Latest full catalog classification: **29,466 FULL / 2,602 PARTIAL**, 32,068 Commander-legal cards. Four expected promotions from checkpoint48: Lashwhip Predator, Lumbering Megasloth, Closing Statement, Blood for the Blood God!. Zero prior FULL losses, unexpected promotions, or missing promotions. **4 of1,500 additional completions verified;1,496 remain toward the requested target**. Classification FULL is not a guarantee of every interaction.

Permanent audit: [checkpoint49-coverage.json](research/checkpoint49-coverage.json). Frozen716 parsed modules `/tmp/fyodor-catalog49-root-snapshot`, exact SHA256 map `/tmp/fyodor-catalog49-root-source-hashes.json`; native inventory `/tmp/fyodor-fortyninth-root-inventory.json`, full actual-database canonical proof4. Snapshot mypy716, configured Ruff, native core54 all PASS. Focused gates: Lashwhip6 including cold; Megasloth6 including cold and actual trample; Closing Statement7 including cold; Blood for the Blood God!5 including cold. Related runs99,123,113,33 overlap and are not a global unique test total. Source-scoped types and owned Ruff passed.

Sunglasses of Urza and Founding the Third Path remain isolated staging; no admission or new count is claimed. Prior unadmitted research remains preserved. Continue remaining card rules; the1,500-card goal is not complete.

## CHECKPOINT48 VERIFIED — CONTINUING BATCH49

Batch49 root audit in progress: frozen716 parsed app/tools modules `/tmp/fyodor-catalog49-root-snapshot`, SHA256 map `/tmp/fyodor-catalog49-root-source-hashes.json`; exact expected4 promotions Lashwhip Predator, Lumbering Megasloth, Closing Statement, Blood for the Blood God!. Final catalog counts remain checkpoint48 until full diff closes. Blood for the Blood God! five focused cases PASS including genuine cold, native all-player death-history discount and whole discard/draw/damage/self-exile sequence;33 parser regressions PASS. A narrow self-name normalization retains terminal sentence punctuation when the printed name itself ends in! or?.

Post-snapshot Closing Statement: seven focused native/canonical cases PASS including genuine cold, own-end-step discount, own main phases/opponent end-step full cost, destruction and optional counter target.113 shared cost/condition regressions PASS; two scoped types and owned Ruff PASS. Actual database canonical read; official rulings fetch returned HTTP400, so no new ruling source is claimed. Exact current-step condition is evaluated alongside active-player ownership. Outside checkpoint48 audited totals.

User target: complete at least **1,500 additional cards** from checkpoint48; target **30,962 FULL / at most1,106 PARTIAL**. Planning groups and deduplicated affected-card lists are in [remaining1500-plan.json](research/remaining1500-plan.json); these are priorities, not completed work.

Post-snapshot Lumbering Megasloth: six native/canonical cases PASS, including genuine cold reload, actual paid-cost receipts, individual counters on all players and permanents, speed/nonpermanent exclusions, green cost floor, enters tapped, and actual chosen trample damage. Shared value/counter/Lashwhip regression run123PASS (overlaps focused cases); scoped values mypy and owned Ruff PASS. Outside checkpoint48 totals pending combined catalog audit.

Latest full catalog classification: **29,462 FULL / 2,606 PARTIAL**, 32,068 Commander-legal cards. All5 expected promotions appeared: Wicked Akuba, Sailors' Bane, Hearth Elemental // Stoke Genius, Quarum Trench Gnomes, Flotsam // Jetsam. Zero prior FULL losses and no unexpected or missing promotions. Permanent evidence: [checkpoint48-coverage.json](research/checkpoint48-coverage.json). Stable snapshot713 Python modules, SHA256 map `/tmp/fyodor-catalog48-source-hashes.json`, full native inventory `/tmp/fyodor-fortyeighth-inventory.json`;713 app/tools mypyPASS and configured snapshotRuffPASS. These are coverage classifications; automation remains incomplete.

Focused production: Akuba13 unique cases including1 genuine cold +129 targeting/parser/core-related cases; Sailors/Hearth16 cases including2 genuine cold +92 cost-related; Quarum21 including2 genuine cold +203 related; Flotsam/Jetsam18 including1 genuine cold. Owned types3+2+4 and leaf types passed. Counts overlap and are not a global deduplicated test total.

Post-snapshot batch49: Lashwhip Predator native6 including1 genuine cold +99 cost/condition-related +1 scoped typecheckPASS, outside the classification total. Sunglasses of Urza live-permission spending foundation is isolated and under review. Founding the Third Path remains unadmitted: its paid spell-copy X menu incorrectly treats AUTO affordability as a legal limit; native strict-xfail counterexample is retained and a typed Other-number continuation is being staged. Hall of Gemstone remains held for correct World-rule support. Continue automatically; do not mark all cards finished.

## CHECKPOINT47 VERIFIED — CONTINUING REMAINING CARDS

Latest full catalog classification: **29,457 FULL / 2,611 PARTIAL**, 32,068 Commander-legal cards. All5 expected promotions appeared: Bogardan Phoenix, Rix Maadi Guildmage, Security Rhox, Reno and Rude, Diluvian Primordial. Zero prior FULL losses and no unexpected or missing promotions. Permanent audit summary: [checkpoint47-coverage.json](research/checkpoint47-coverage.json). Stable native audit snapshot `/tmp/fyodor-catalog47-snapshot`,711 parsed modules with SHA256 map; native inventory `/tmp/fyodor-fortyseventh-inventory.json`. Automation remains incomplete; these are coverage classifications.

The large colored-multikicker boundary is repaired: internally generated RulesMana labels and exact PaymentRecord.total_cost no longer reject valid costs merely for exceeding200characters. Numeric limits, action mana deltas and the existing bounded display prompt remain intact. The former strict-xfail is now three passing native tests:67 and1000 actual colored multikickers, and a genuine cold SELF1000 payment with full exact cost/mana receipt. Related payment/quantity/privacy35PASS; schemas2 scoped typesPASS. Anrakyr's previously recorded colored-cost closure hold is resolved.

New cards: root Phoenix11 focused (2cold), Rix9 focused (1cold) plus66 parser/selector regressions; Security Rhox13 production (2cold) plus220 related and4 scoped types; Reno11 production and Diluvian15 production (24 native, including2cold, plus2 canonical gates). Shared full app/tools mypy711PASS, core54PASS, app/toolsRuffPASS. Per-stream counts overlap, not a deduplicated global test count. See code/tests and audit summary; /tmp logs are session-local supporting artifacts.

Batch48 continues: Quarum Trench Gnomes typed persistent mana-replacement staging; Flotsam // Jetsam native per-opponent freecasting staging; Wicked Akuba source-incarnation targeting research. Hall of Gemstone remains held for a correct World-rule foundation. This checkpoint does not mean all cards are finished. Older sections below are historical snapshots and may describe issues since resolved.

## PR handoff — work preserved, automation remains incomplete

Latest completed full catalog classification audit: **29,452 FULL / 2,616 PARTIAL**, 32,068 Commander-legal cards. All18 expected promotions from checkpoint45 appeared, with zero prior FULL losses, unexpected or missing promotions. Permanent audit summary: [checkpoint46-coverage.json](research/checkpoint46-coverage.json). Classification FULL is not a claim that every card rule is finished.

Known open issue: large colored multikicker payments can exceed generated label/prompt/PaymentRecord string limits. The actual Gnarlid Pack67-multikicker counterexample is preserved in `backend/tests/test_rules_multikicker_receipt47.py` as strict xfail. The platform numeric range is0–1000, not a Magic rules maximum. Anrakyr passed15 focused production cases, but its final semantic closure is held until this shared boundary is repaired. Reno and Rude and Security Rhox remain unadmitted staging. Four agents hit usage limits; work is paused to create this PR at the user's request.

Post-audit Bogardan Phoenix: exact production leaf passed11 distinct focused cases, including2 genuine cold branches (first9 suite plus expanded4 overlapping cases); scoped typecheck passed. It is outside the fixed18-promotion checkpoint46 snapshot and is not included in29,452. All source, tests, unfinished prerequisites and research are included for continuation. Pending isolated proposals are preserved under `docs/research/pending/` and are not installed automation.

Validation of the checkpoint46 source: full app/tools mypy710 modules; backend core54; configured snapshot Ruff; no diff whitespace errors. Latest focused production streams and historical validation are recorded below. The entire accumulated change has not received a fresh full-suite run; use the focused evidence as recorded, not as a claim that every test passes.

## CHECKPOINT45 VERIFIED — BATCH46 ACTIVE (CONTINUE AUTOMATICALLY)

**29,434 FULL /2,634 PARTIAL**, commanders **3,125/3,502**, total32,068. **30 verified intended promotions**, ZERO prior44 FULL losses, unexpected or missing promotions. Full native catalog `/tmp/fyodor-fortyfifth-inventory.json`, verified diff `/tmp/fyodor-fortyfifth-verified-diff.json`, exact expected30 `/tmp/fyodor-fortyfifth-expected.json`; all30 fresh canonical rows FULL in fixed audit snapshot `/tmp/fyodor-fortyfifth-canonical-proof.json`. Snapshot `/tmp/fyodor-catalog45-snapshot`, exact source hashes `/tmp/fyodor-catalog45-source-hashes.json`. Full app/tools mypy706 modules PASS `/tmp/fyodor-fortyfifth-full-mypy.log`; final core54 PASS `/tmp/fyodor-fortyfifth-final-core.log`; actual app/toolsRuff and configured snapshotRuff PASS, diff check0bytes. No commits/push/deploy.

Streams: root5 (Revenant14; Inspired Ultimatum+Bonecache19; Spider11 incl3truecold; collateral Wilt7 incl1truecold), native surveil foundation13 distinct incl5truecold +128 affected and78 history regressions; mana1 Codie30 +105 related; random2 Hellkite/Clay53native+2coverage and279related; layers Tablet31/4cold+220related plus dynamic-life5/49cases/6cold+88related; counter5 production82+67related; prevention5 production55+91related (combined146); exile6 production53native+6coverage. Counts are perstream and overlapping, not global totals. Root5 manifest `/tmp/fyodor-life45-admitted-expected.json`; other explicit manifests frozen into expected30. Wilt was discovered by full inventory, traced to counted graveyard-departure grammar, independently read canonical/all official rulings and passed native7 before admission. Anrakyr is withdrawn/provisional (native free-cast multikicker6/direct20 frontier), not counted.

Batch46 continues automatically; no new global total is claimed before its native catalog audit. New admissions: Haunted Angel/Cyclopean Giant/Brine Hag (`/tmp/fyodor-death46-admitted-expected.json`, native11+8 focused); Dromoka's Command/Winds of Qal Sisma/Glittering Lynx/Glittering Lion (`/tmp/fyodor-prevention47-admitted-expected.json`, production48); Captain Rex Nebula (production40+21 related); exile5 Extract Brain/In Search of Greatness/Sorcerous Squall/Talent of the Telepath/Black Widow (`/tmp/exile-authority46-admitted-manifest.json`, 64 native+5 canonical gates). Each is canonical baseline45 PARTIAL→live FULL, subject to final regression/catalog checks. Native fixed-source-life sequencing prerequisite passed4 focused+74 related and2 owned typed modules; Font itself remains PARTIAL. Static grant capture is live; Leech remains PARTIAL. Latest capture/layer/protection run170PASS plus one outdated Restless Spire manual expectation; expectation corrected because existing exact native Spire animation/ability-wipe coverage already exists, targeted rerun in progress. Tangled Colony is live provisional, tests in progress; do not count it. Mana producer13-file isolated candidate under full root review/types/native/AUTO checks; not installed. Multikicker numeric UI reviewed, backend isolated/cold/negative gates pending; Anrakyr still unadmitted. Four subagents hit account usage limits, their files/logs preserved; root and two remaining agents continue. Never final-stop at this checkpoint; continue all remaining cards.

### Batch46 full catalog audit active; batch47 implementation continues

Fixed source snapshot `/tmp/fyodor-catalog46-snapshot` has710 parsed Python modules; exact SHA256 map `/tmp/fyodor-catalog46-source-hashes.json`. Expected18 promotions `/tmp/fyodor-fortysixth-expected.json`; all18 actual canonical database rows baseline45 PARTIAL→snapshot FULL `/tmp/fyodor-fortysixth-canonical-proof.json`. Native full catalog running `/tmp/fyodor-fortysixth-inventory.json`; do not claim a new global total before final diff. Actual full app/tools mypy710 PASS `/tmp/fyodor-fortysixth-full-mypy-final.log`; core54PASS `/tmp/fyodor-fortysixth-core-final.log`; configured snapshotRuffPASS `/tmp/fyodor-fortysixth-snapshot-ruff.log`, diff checkPASS.

Exact admissions now closed: root5 Haunted Angel/Cyclopean Giant/Brine Hag/Tangled Colony/Mistmoon Griffin (38 distinct focused cases across suites, including5 true cold; roots shared older death19 related PASS); prevention4 Dromoka/Winds/Glittering Lynx/Lion48 native production, capture/layers/protection170PASS plus old stale Spire expectation corrected and133 targeted regressionsPASS; random Rex40+21related; mana Myr Superion/Imperiosaur38 native including5 truecold +98related +19Jegantha (3cold),12 scoped types; exile6 Extract Brain/Greatness/Squall/Talent/Black Widow/Anrakyr78native+6canonical, quantity12 native including cold,67 kicker regressions,45 UI tests/typecheck,5 scoped types. Perstream counts overlap and are not a global deduplicated test total. Immutable exile manifest `/tmp/exile-authority46-admitted-manifest-immutable.json`, mana `/tmp/fyodor-mana46-admission-manifest.json`.

Batch47 live work is outside the snapshot: Bogardan Phoenix exact leaf first9 native casesPASS, expanded original-incarnation/cold branches and types pending; Security Rhox selected alternative-offer producer receipt staging; Reno and Rude native free-cast staging. Never stop at the checkpoint. Four quota-blocked agents remain blocked; root and mana/exile agents continue. No commits/push/deploy.

## CHECKPOINT44 VERIFIED — BATCH45 ACTIVE (CONTINUE AUTOMATICALLY)

**29,404 FULL /2,664 PARTIAL**, commanders **3,123/3,502**, total32,068. **26 verified intended promotions**, ZERO prior43 FULL losses, unexpected or missing promotions. Full native catalog `/tmp/fyodor-fortyfourth-inventory.json`, verified diff `/tmp/fyodor-fortyfourth-verified-diff.json`, expected26 `/tmp/fyodor-fortyfourth-expected.json`; fresh canonical26 allFULL `/tmp/fyodor-fortyfourth-canonical-proof.json`. Night Shift and next held6 remain truthfully PARTIAL `/tmp/fyodor-fortyfourth-held-canonical-proof.json`. Core108 PASS `/tmp/fyodor-fortyfourth-core.log`; final full mypy690 modules PASS `/tmp/fyodor-fortyfourth-final-mypy.log`; app/toolsRuff and git diff check PASS. No commits/push/deploy.

Admitted streams: root6 (59 focused, including7 truecold;126costrelated); mana2 Jegantha/Nexos (final313 native+9ownedtypes); exile6 (51 production,200 priorauthority/cold/privacy related); counter3 (77focused,94related); random1 Ral (27productionincl3cold); layers2 (18productionincl3cold,22mixedfoundationincl6cold,186related); prevention6 (41+28+16production and71+116+48related). Counts are perstream and overlapping, not a global sum. Every exact admission has native complete-card/negative/saved-process proofs; Bloatfly repeated cached-rider mutation repaired by immutable owned list construction and repeat actualcasts.

Batch45 central audit IN PROGRESS against baseline44: expected29 `/tmp/fyodor-fortyfifth-expected.json`; all29 fresh actual canonical rows FULL `/tmp/fyodor-fortyfifth-canonical-proof.json`. Stable source snapshot `/tmp/fyodor-catalog45-snapshot`, exact hashes `/tmp/fyodor-catalog45-source-hashes.json`; full native inventory running `/tmp/fyodor-fortyfifth-inventory.json`. Do not claim a new global total before complete diff. Agents continue new staging/live work independently; later source changes are outside this audited snapshot until separately verified. Full current app/tools mypy706 modules PASS `/tmp/fyodor-fortyfifth-full-mypy.log`; post-surveil core54 PASS `/tmp/fyodor-fortyfifth-core-final.log`; diff check PASS. Prior checkpoint44 verified totals remain authoritative.

Batch45 snapshot admissions: root4 (Revenant14; Inspired Ultimatum+Bonecache19; Spider11 incl3cold), native surveil foundation13 distinct incl5cold +128 affected and78 history regressions; mana1 Codie30 +105 related; random2 Hellkite/Clay53native+2coverage with279related; layers Tablet31/4cold+220related and next5 dynamic-life49/6cold+88related; counter5 production82+67related; prevention next5 production55+91related (combined146); exile6 production53native+6coverage. Stream counts overlap, not global sums. Root manifest `/tmp/fyodor-life45-admitted-expected.json`; frozen expected29 unions explicit new-only manifests. Anrakyr withdrawn/provisional because native immediate free-cast multikicker menu6/direct kicker20 limits remain unresolved; it is not counted. Night remains PARTIAL. Native surveil instruction-scoped retained refs exclude only kept original objects, defer shuffles until all selected616 moves finish, preserve shuffle multiplicity701.24f, complete GY ordering before following draws, and never rewrite genuinely shuffled hidden-object refs.

Continue all remaining cards automatically. Current independent work includes mana exact producer provenance/ordinary AUTO preservation, Rex crash test, Font authoritative life-payment occurrences, Leech native granted-effect ancestry and turn-start continuation, Extract Brain private viewer cleanup, Dromoka/Winds and exact ability-loss semantics, and additional root death triggers. No checkpoint stop.

## CHECKPOINT43 VERIFIED — BATCH44 ACTIVE (CONTINUE AUTOMATICALLY)

**29,378 FULL /2,690 PARTIAL**, commanders **3,116/3,502**. **32 verified intended promotions**, zero prior42 FULL losses, zero unexpected/missing. Full native catalog `/tmp/fyodor-fortythird-initial-inventory.json` compared against corrected42 (Night remains PARTIAL), verified diff `/tmp/fyodor-fortythird-verified-diff.json`, exact expected32 `/tmp/fyodor-fortythird-expected.json`. Fresh canonical32 allFULL `/tmp/fyodor-fortythird-canonical-proof.json`. Core108 PASS `/tmp/fyodor-fortythird-core.log`; full final mypy661 modules PASS `/tmp/fyodor-fortythird-final-mypy.log`; app/tools Ruff and git diff check PASS. No commits/push/deploy. Continue remaining cards automatically.

New43 streams: root7 (49 focused,9 truecold +25 target/modal related); exile11 (102 native production +2 native life-operation foundation, existing-FULL Triskaidekaphobia repaired); random4 (83 focus incl10 truecold, related92+37 and shared token/transform116); counter3 (OutofTime11/Shilgengar27/Moxite18,133 cost regressions incl fixed Spirit); layers2 (30 focused+2 cold,133 related); prevention5 (63 production, final ownership guard33+47 related). Counts are perstream, not a deduplicated global test total. Combat foundation has30 native focused incl6 truecold,329 related plus corrected stale refusal/native Spiritualize proof and current-file final56 PASS. All admitted cards have native whole-card/negative/cold proofs; next44 candidates remain unregistered pending their own gates.

44 production admissions are awaiting the combined audit: root first5 (Ajani, Sorin, Resolute Archangel, Game Over, One Ring) have43 focused cases including5 genuine cold plus126 cost regressions; Welcome the Dead has completed staged native/history/cold gates and is in adapter-free production rerun. Layers Biorhythm/Profane18, mixed-life foundation22, related186 are green. Mana Jegantha/Nexos whole native313 and owned9 types are green. Counter Invigorate33/Goldberry23 + movement38 are green, Bloatfly final immutable-rider production rerun pending. Exile six final51, prevention five production41+28 and related71+116, random Ral27 are green. These stream counts overlap and are not a global sum. Combined new-only manifests and inventory44 must close before any new total is claimed.

Central44 audit active: exact provisional26 `/tmp/fyodor-fortyfourth-provisional-expected.json` all baseline43 PARTIAL, fresh canonical26 allFULL `/tmp/fyodor-fortyfourth-canonical-proof.json`. Root Welcome production16 (15native including2truecold +wholegate) PASS and root manifest now6. Counter Bloatfly21 production +24related final PASS; counter manifest3. Saga production15 plus corrected actualStifle1 PASS; related final running and admitted union stillfirst5 untilclosed. Core108 PASS `/tmp/fyodor-fortyfourth-core.log`; full mypy689 modules PASS `/tmp/fyodor-fortyfourth-mypy.log`; app/toolsRuff/diff PASS. Full native inventory44 session8446 running, sources frozen. No new global total until complete baseline43 diff closes.

Shared foundation44 includes atomic mixed-life changes, chosen raw-cost-X provenance with legacy unknown separated, exact selected cast authority, native companion physical deck validation, explicit opponent-gain cost receipts, previous-own-combat memory (Hellkite exact leaf held), and truthful legacy graveyard-history refusal. Season and Tablet exact hooks remain held; Hellkite global attack-tax regression staged, not counted. Welcome production source hooks provisional until rerun closes. Prepare44 full native catalog against checkpoint43, canonical probe, core108, full mypy and Ruff/diff. Continue remaining cards automatically after audit; no checkpoint stop.

## CHECKPOINT42 CORRECTED — BATCH43 ACTIVE (CONTINUE AUTOMATICALLY)

**29,346 FULL /2,722 PARTIAL**, commanders **3,110/3,502**. **40 verified promotions** from checkpoint41; zero prior41 FULL losses. The original41-promotion audit overcounted Night Shift of the Living Dead: numeric rules work, but accepted-use life payment for a symbolic planar die is unimplemented. Restored truthful PARTIAL through exact coverage prerequisite; numeric runtime unchanged, corrected native/cold subset5 PASS `/tmp/night42-corrected-coverage-numeric-cold.log`. Fresh canonical Night PARTIAL, other six random42 cards FULL `/tmp/night42-corrected-canonical-proof.json`.

Amended historical full catalog snapshot `/tmp/fyodor-fortysecond-corrected-inventory.json` preserves all original full-scan rows except Night, replaced by fresh native inventory classification; this is an explicit correction, not a new whole-catalog scan. Corrected40 manifest `/tmp/fyodor-fortysecond-corrected-expected.json`; baseline41 corrected diff `/tmp/fyodor-fortysecond-corrected-diff.json` has ZERO unexpected/missing promotions or prior41 FULL losses. Original41-promotion artifacts are preserved as superseded evidence. Final42 checks remain646 typed modules, core108, discard/APNAP59, app/tools Ruff/diff PASS. Use corrected42 as the next full inventory baseline.

43 live provisional/completed gameplay streams continue: root first4 production18 (14 native gameplay +4 canonical gates) +4 genuine native cold cases PASS; manifest `/tmp/fyodor-life43-admitted-expected.json` exact4, scoped3 types PASS. Cosmic Rebirth newly live provisional6 native cases PASS, pending fizzle/cold before admission; corrected118.12 receipt semantics. Layers Mantle/Unlife2 production30 with2cold and related133 (final closure pending), random Neverwinter Hydra1 production20 with3cold, exile Lifestream/Rivaz/Dance3 production23 with4cold. Separate43 manifests preserve42 evidence. More unimported shared prerequisites are reviewed/proved; all six agents continue automatically. No final checkpoint stop, no commits/push/deploy.

### Batch43 root production — seven cards complete; central audit pending

Worldfire, Their Number Is Legion, Cruel Ultimatum, Angelic Skirmisher, Cosmic Rebirth, Benevolent Offering, and Erebos's Intervention now have adapter-free native proofs. Six-card suite39 PASS `/tmp/fyodor-life43-six-production-final.log`; Erebos native9 PASS `/tmp/fyodor-life43-erebos-native-corrected.log` plus actual Twincast1 PASS `/tmp/fyodor-life43-erebos-copy.log`. These are49 focused cases (43 gameplay, including9 genuine fresh-process continuations, and6 whole-card coverage gates), not added to earlier overlapping per-card proofs. Fresh canonical seven-card check `/tmp/fyodor-life43-seven-canonical-proof.json`; exact new-only manifest `/tmp/fyodor-life43-admitted-expected.json` is7. Erebos's native target group retains announced X and optional multiplier2 through the ordinary targeting/copy/save path; default target behavior unchanged. Target/modal related checks and scoped type checks pending. Invigorate actual opponent-gain alternative-cost foundation delegated to counter owner; no provisional admission. Other streams continue; verified global total remains corrected42 until full43 scan/diff/checks finish.


## CHECKPOINT42 ORIGINAL AUDIT — SUPERSEDED BY NIGHT SHIFT CORRECTION BELOW

**29,347 FULL /2,721 PARTIAL**, commanders **3,110/3,502**. **41 intended promotions; ZERO prior FULL losses, unexpected promotions, missing intended cards or catalog changes.** Final dedicated parallel inventory30130 CLOSED0 `/tmp/fyodor-fortysecond-final-inventory.json`; exact41 manifest `/tmp/fyodor-fortysecond-expected.json`; verified diff `/tmp/fyodor-fortysecond-verified-diff.json`. Fresh canonical41 ALLFULL `/tmp/fyodor-fortysecond-final-canonical.log`. Final isolated full app mypy **646 modules PASS** `/tmp/fyodor-fortysecond-final2-mypy.log`; core83 +API/history/privacy25 **108 PASS**; full app/tools Ruff and diff PASS. Discard/APNAP related59 PASS after native per-player counts. No commits/push/deploy.

Production stream evidence (per stream, not deduplicated totals): root14 native49 including7 earlier cold classes plus2 Blim cold cases; layers Neurok18 with3cold +201 broad/89 prior related, Souls10 with1cold +116related; mana8 complete native production gates incl Ozai12/Esper11 and precise-mana11regressions; prevention3 production39 plus7sourcebudget and130related, Shoal25 cost prerequisites+154related/1existing skip but Shoal body remains PARTIAL; random7 production98 plus4history prerequisites,15 actual cold,47+38related; counters5 canonical48 +6foundation/213related; exile2 production14 including2cold +200prior related, shared7types/ownedRuff. All six production streams held for the final cut.

Release43: root life_sequences43 remains unimported/staged with Worldfire1, Legion4, Skirmisher5, Cruel4 distinct current native cases PASS (14), more negative/cold gates pending. Mantle/Unlife24 staged outcomes and native Scroll Thief own-player combat regression identified; exact hooks held. Random Hydra19 isolated native cases with explicit test interceptors remain unregistered; next reviewed entry integration after release. Exile18 remaining recipes unregistered; mana8 remaining foundations held; counter Shilgengar unimported; prevention joint bridge actual engine/cold stage unimported. Continue automatically until all cards are done, without a checkpoint final stop.

## CHECKPOINT41 VERIFIED — BATCH42 ACTIVE (CONTINUE AUTOMATICALLY)

Batch42 final audit is running with **41 intended promotions**, exact manifest `/tmp/fyodor-fortysecond-expected.json`. All six streams hold production sources while continuing unimported next-card staging. Root14 native49 cases complete (includes Blim4, two truecold); related discard/APNAP59 PASS. Dedicated full inventory session30130 `/tmp/fyodor-fortysecond-final-inventory.json` is authoritative pending completion; the earlier slow pool-report process was terminated and is NOT inventory evidence. Isolated app mypy645 PASS `/tmp/fyodor-fortysecond-isolated-mypy.log`, final isolated rerun646 modules PASS `/tmp/fyodor-fortysecond-final2-mypy.log` (two staged root43 local-variable type errors corrected); shared-cache internal tool error is not a product failure. Core83 PASS `/tmp/fyodor-fortysecond-final-core.log`, additional API/history/privacy25 PASS `/tmp/fyodor-fortysecond-final-api-history.log` (108 combined core checks); app/tools Ruff PASS. Do not claim checkpoint42 verified until exact full catalog diff and final checks close. Root43 new life sequences remain unimported/staged; Worldfire/Legion five expanded native cases and Skirmisher five distinct cases passed; Cruel sequential native proof in progress. Mantle/Unlife staged by layers owner, exact hooks held. Continue automatically after this audit, no permission needed.

**29,306 FULL /2,762 PARTIAL**, commanders **3,101/3,502**. **72 intended promotions; ZERO prior FULL losses, unexpected promotions or missing cards.** Repaired final inventory37237 CLOSED0 `/tmp/fyodor-fortyfirst-repaired-inventory.json`; verified diff `/tmp/fyodor-fortyfirst-verified-diff.json`; expected72 `/tmp/fyodor-fortyfirst-expected.json`. Fresh canonical76 (72 new +4 restored regression cards) ALLFULL `/tmp/fyodor-fortyfirst-repaired-canonical.log`. Repaired full mypy22826 CLOSED0 **635 modules PASS**, core32181 CLOSED0 **105 PASS**, full app/tools Ruff and diff check PASS. No commits/push/deploy.

Final audit repaired four regressions from correctly preserving literal named-object references: ApproachSecondSun, Ebondeath, RelentlessRats, BrothersYamazaki. Fixed native consumer semantics (literal names remain fixed when source is copied/renamed); **135 named regressions PASS**, including real Sakashima copies, legend collision and exact not-named death history. Final catalog rescanned all cards after repair; no losses remain. Earlier failed-final scan is not accepted evidence.

Per-stream evidence, not deduplicated totals: root9 34 focused +124 selected related; exile20 200 distinct; random19 99 focused (80 gameplay +19 canonical gates) +170 distinct related; characteristic3 27 gameplay +2 canonical gates +106 related; mana6 full native gates; prevention2 Nova16 +Coil21; counter13 clean canonical66 +Rise cold1, foundation16 and66 related. Every stream's genuine native pending/fresh-process gates passed before acceptance.

All six agents released42 after verification. Layers native graph wiring now authorized after actual Neurok dependency/raw-table/source-ability counterexamples; Neurok stays PARTIAL until production BF/entry, cold and broad regressions pass. Prevention3 staged39 native cases may register then rerun production; cross-recipient frontier remains gated on actual discovery/chooser/save/commit, source/lineage and source-batch prototypes do not count as card admission. Random25 plan approved with bounded dice-cost/combat/retarget foundation review gates; exile20 and mana16 continue staged whole-card work. Counter next5 plus cannot-remove/untap-cost foundation approved; held Call grouping/OutofTime/Panther/Goldberry remain explicit gates. No exact hook or parser-only FULL claim substitutes whole printed gameplay.

Root42 now has 14 live cards with native production proofs: Tenacity, From Under the Floorboards, Courageous Resolve, False Cure, Talus Paladin, Lich's Tomb, Expel the Unworthy, Archon of Coronation, Curse of Vengeance, Vigorous Charge, Mornsong Aria, Heroic Feast, Sengir the Dark Baron, and Blim Comedic Genius. First13 have45 distinct native cases; Blim adds4 production cases, including2 genuine fresh-process pending multi-player discard cases. Blim freezes controlled-not-owned counts after actual combat control transfer, collects all private APNAP choices before one discard batch, and preserves original controller even when gifting itself. Root expected manifest `/tmp/fyodor-life42-admitted-expected.json` is14. Souls of the Faultless is delegated to layers owner and remains gated pending complete native production proofs. Global total remains the verified checkpoint41 figure until a complete42 catalog audit. Continue automatically until all cards are done.

## CHECKPOINT40 VERIFIED — BATCH41 ACTIVE (DO NOT STOP)

**29,234 FULL /2,834 PARTIAL**, commanders **3,091/3,502**. **91 verified intended promotions; ZERO FULL losses, missing or unexpected promotions.** Finalinventory3176 CLOSED0 `/tmp/fyodor-fortieth-final-inventory.json`; verifieddiff `/tmp/fyodor-fortieth-verified-diff.json`; expected91 `/tmp/fyodor-fortieth-expected.json`. Freshrepository canonical91 probe31573 CLOSED0 ALLFULL. Fullmypy42659 CLOSED0 **588modulesPASS**; selectedcore30234 CLOSED0 **99PASS**; fullappRuff/diffPASS. Every40stream actualwholecard gameplay/negative/cold proofs complete; tokenfinal59fullrun+2later=61focus,130related+6combat; random61focus+202related anddelegated27+11. Perstream evidence below, notdeduplicated totals. No commits/push/deploy.

41livehooks RELEASED after this audit only for cards with completed nativeprinted/negative/cold proofs. Allsixagents notified. Baseline is FINAL40inventory above. Root10 variablelife (BlackPanther delegatedtokenowner), exile20, random22incllayers3, mana remaining6, prevention frontier/Nova. Neurok actual613.6 pipeline4fail+2controlPASS preserved for later soundgraphfoundation; no solvermutation. Continue automatically until usergoalcomplete, no checkpoint stopping.

## BATCH40 FINAL AUDIT ACTIVE — CONTINUE41

Provisional **29,234 FULL /2,834 PARTIAL**, commanders3091/3502. Initialinventory67437 CLOSED0 EXACT91 intended promotions, ZERO FULL losses/unexpected/missing: `/tmp/fyodor-fortieth-diff.json`. Freshrepository canonical91 probe31573 CLOSED0 ALLFULL. Core30234 CLOSED0 selected99 checks PASS (engine/API/history/reconnect/recovery/migration/snapshots/views/protocolprivacy/collections/offlinedecks). Final2mypy42659 CLOSED0 **588modulesPASS**; fullappRuff/diffcheckPASS after owned4typeerrors and importformatting fixed. Finalinventory3176 running `/tmp/fyodor-fortieth-final-inventory.json` after Encore/Myriad provenance repairs; tokenfinalfocused stillrunning. Do not yet claim verified40cut until both finish.

Finalheld gameplay evidence: root20=37focus+21related +Flash2 19focus+56related; exile20=92unique; prevention15=53focus+5targetregression plus earlier343foundation; mana9=26initial+7Pendant+26attachmentregressions and3pausefamilies; random21=61unique mainleaf+202related and delegated27focus+11reflexiverelated; Circle1=7focus+7related. Token5 initial50focus+130related +truecold actual ThreeDog/Adeline/Myriad/Encore terminal/provenance checks, finalexpandedfocuspending. Counts perstream, not deduplicated totals.

41 continues concurrently: exile20 completeallprintedplan approved, staging bounded selectedauthority keyword/alternative, duration and C-onlyspend prerequisites; mana remaining6 includes stagedSasaya/Class/Ugin plus others, actual reveal-cost exactOID duration registry and existingbody borrowed_link_scope propagation approved; prevention B pure affine integer solver19tests(notnativeadmission), Nova delegatedannouncement staged; layers Neurok actual intercycle dependency counterexample and isolatedsoundSCC foundation; random22read-onlyplan; root10 canonical+rulings fullyread /tmp/fyodor-life41-plan.md and unregistered life_card_outcomes41.py staged. No41exactcoveragehooks before40cut. Root WandIth transferredrandom. Native dependencies require actual proofs; no count-only admission. Continue automatically, no commits/push/deploy.

## CHECKPOINT39 VERIFIED — BATCH40 ACTIVE (DO NOT STOP)

**29,143 FULL / 2,925 PARTIAL**, commanders **3,078/3,502**. **116 verified promotions =114 intended+2 collateral Renegade Krasis/Rite of the Raging Storm; ZERO FULL losses/missing intended cards.** Inventory17116 CLOSED0 `/tmp/fyodor-thirtyninth-inventory.json`; expected114 `/tmp/fyodor-thirtyninth-expected.json`; verifieddiff `/tmp/fyodor-thirtyninth-verified-diff.json`. Current canonical116 probe8347 CLOSED0 ALLFULL (earlier probe62684 caught Six-Sided Die normalization regression, fixed before acceptance). Final2 mypy73478 CLOSED0 **580 modules PASS**; final core84560 CLOSED0 **91PASS**; app Ruff/diff PASS. No commit/push/deploy. Continue automatically.

Per-stream final evidence (not deduplicated global totals): Root20 **36focus incl4cold +121related=157PASS**; Counter15 **48focus+63related=111PASS**; Flash19/self-layer and nativeblocker **280backendPASS +92frontend/buildPASS**; Temur15+2collateral **54focus+85priorrelated+47newrelated=186PASS**; Carpet13 **196uniquePASS**; Steel12 **129focus incl8cold+110parentrelated=239PASS**; Pal20 **61randomfocus+150related including7announcementCPS=211PASS**, six own true cold classes. Pal's old Rod tap assertion corrected under602.2b/601.2g→601.2h: mana abilities finish before nonmana totalcostpayment; final tapped/stack-once/life39 warm+restored verified. All six agents'39 PTYs closed, production sources held.

Native39 fixes proved: targetless blocking statusCR506.4b; full self-layered Kaito/Warden613.6 under Humility; parameterized native Ward/Annihilator; actual planned-counter prospective tapped entry; copied token final intrinsic tapped qualifications preserving explicit tapped instruction; Rite intrinsic abilities exclude added Food and survive copying; existing Brood Keeper/Triskelavus intrinsic text appends preserving Flying; actual spellX/current-LKI/resolvedX separate from paidX; original actor/source provenance on triggered land damage; frozen trusted ability announcement survives sacrificing source/target during mana payment; bounded raw and kept-die saved cursors without reroll/partial facts. Exactly six39 proposed cards remain gated: Neurok, Scion Halaster/Reed Richards, Winter's Night, Jeweled Amulet/Ice Cauldron.

Batch40 live hooks RELEASED after this cut. Approved plans fully read: root20 life/history (18own +Flash Gollum/Blood Tyrant), Carpet20 exile packets (Jace multi-library inspection gated), Temur5 grouped optional token replacements (multi-defender creation ancestry under rules research), Counter22 prevention outcomes in staged prerequisite groups (Coil/batch-budget/Nova gates), Steel15 mana outcomes (each independent line must pass). No artificial targetcount/FULL claims: real canonical whole-card gameplay + meaningful negatives + true pending fresh-process saves required. Root18 live native **37focused including6actualfreshprocesscold +21related PASS** (34native all +3known/unknown entry-history boundaries). Flash2 live **19focused incltrue pending616cold+56related=75PASS**. Root20 canonical freshrepository allFULL; no20catalogclaimuntil40audit. Carpet22stagedproofs, Steelstraightforward6canonical positives, Temur8foundationproofs, CounterA343focused/related (overlaps48older redirection tests) complete before canonical outcomes. Current imported40 foundations were dependency-first and included in580module final audit; no40canonical parser hooks existed at39cut.

Current40 integration: exact91 intended `/tmp/fyodor-fortieth-expected.json`, ALLbaseline39PARTIAL: root20+exile20+token5+prevention15+mana9+random21+Circle1. Provisionalinventory67437 running `/tmp/fyodor-fortieth-inventory.json`; may overlap Pendant ninth hook, so finalrescanifclassificationchanged. Earlymypy82663 CLOSED1 only3errors/583modules, respectiveowners fixed random214listannotation, permissions1676optionalorigin, replace784exceptshadow. Next finaltypecheckafterstablehelpers. Exile20 **92uniquePASS**, sourceheld; prevention15 **53focus+5targetregression=58PASS**, sourceheld while unregistered crossrecipient pureconstraintprototype8PASS (notnative admission); mana9actualfullprinted positives incl3newpausefamilies/Pendant7realreceipt tests, remaining6+Sasayastaged work; random18native54+delegated3native27 in finalregressions; Circle7nativefocus+7related PASS. Token exact5canonicalFULL andfirst50focusPASS, latestforeach provenance/typedPWattackingterminal/oldmyriaddirectcall repairs stillunder native/coldproofs beforeacceptance. All91provisional untilcatalogdiff+actualgates finish.

Recent rootcompatibility fix: automatic entry origins persisted separately from actual linked life-loss receipts, so Soulgorger's Stifled/suppressed ETB is knownzero while oldsave lacking entryhistory explicitly requests manualresolution ratherthan silently inventingzero. Threeactualnativeboundaries PASS /tmp/fyodor-life-history40-known-entry.log; snapshot/replay preserved.

## CHECKPOINT38 VERIFIED — BATCH39 STARTING (DO NOT STOP)

**29,027 FULL / 3,041 PARTIAL**, commanders **3,064/3,502**. **117 verified intended promotions, ZERO FULL losses or unexpected promotions.** Inventory55959 CLOSED0 `/tmp/fyodor-thirtyeighth-inventory.json`; expected117 `/tmp/fyodor-thirtyeighth-expected.json`; diff and verified-diff `/tmp/fyodor-thirtyeighth-{diff,verified-diff}.json`. Current canonical117 probe16380 CLOSED0 allFULL. Final2 mypy82769 CLOSED0 **562 modules PASS**; core75179 CLOSED0 **91 PASS**; Ruff app+root tests/diff PASS. Every stream's final test sessions CLOSED0 and source frozen.

Per-stream unique passing evidence (not deduplicated global totals): Root22 **46 focused including6 cold +158 damage/value/receipt +91 static conditions =295**; Counter15 **44 focused +179 related =223**; Steel15 **47 focused including5 cold +5 related =52**; Pal20 **37 focused including3 cold +23 related =60**; Temur17 **52 focused +115 related +1 Benthic cold616 =168**; Flash12 **26 focused +153 related =179**; Carpet16 **49 focused +120 related =169**. Root tests were independently authored by Flash/Counter and excluded from their own stream totals above. No frontend changes in38.

Actual native defects corrected and proved: final noncreature effective P/T (CR208.3), legal explicit zero-output mana activation, large public reveal packets, Changeling token transport without losing authoritative copy recipes, queued token-copy/counter616 instructions including older Benthic Anomaly, large pool emptying/Kruphix conversion, and literal-name disjunction for Liu Bei. DoctorIV exact unrestricted Doctor selector proved saving both opponent creature and third-player noncreature Kindred Doctor; 4 natural chapters plus cold save. Root Incite native pending616 proves one simultaneous5-recipient batch, Vortex pending draw replacement resumes cold, Command lethal damage resolves Angel entry before SBA, Chainer doubled modified tokens each deal original frozenX, Selfless reads actual exile CDA power.

Batch39 ACTIVE: intended114 `/tmp/fyodor-thirtyninth-expected.json`, all baseline38PARTIAL. Scope Root20+Counter15+Flash19+Temur15+Carpet13+Steel12+Pal20. Exactly six proposed names gated honestly: Neurok Transmuter (resolved/static layer4 dependency), Scion Halaster/Reed Richards (first-would semantics), Winter's Night (World SBA), Jeweled Amulet/Ice Cauldron (linked-note semantics). All six agents RELEASED39 after full plan read; sources runtime fixes still permitted when genuine failure found. Batch40 Carpet20 exile continuations and Temur5 grouped token-replacement plans fully read/approved for foundation work ONLY; parser/coverage hooks held until39 verified. Parent20 life/history canonical+rulings research staged.

Latest39 progress: Temur15+2collateral **137 unique PASS** (52focus+85related), all39sources held after actual Vizier→Diregraf tap/replacement fix, Rite intrinsic abilities/Food isolation/copy proofs. Flash self-layered Kaito/Warden613.6 and parameterized Ward/Annihilator corrected/proved; actual planned counter preview fixes Authority entry qualification without double application, final regressions active. Steel real spell-X vs paid-X defect corrected with separate exact reference/resolved_x metadata; actual10both-order/LKI/Gadwick/copy proofs PASS, final module8cold active, parent4related76012 active. Pal confirmed legal-announcement cost-payment bug via Plasma host sacrificed to Altar during SuppressionField payment, now implementing server-trusted frozen activation continuation, not client bypass. Counter40 real immediate damage-rider queue prerequisite/82regressions PASS; no40canonical hooks installed. Pre4fullmypy86974 and final116canonicalprobe62684 active. Root40 unimported life_history_outcomes foundation eleven exact candidates drafted, seven initial canonical actual outcomes PASS plus Cradle/Study/Belbe/Warlock continuation tests active; no40coverage claims.

Central39: inventory17116 CLOSED0 `/tmp/fyodor-thirtyninth-inventory.json`, provisional **29,143FULL/2,925PARTIAL**, commanders3078/3502. Diff116promotions=114intended+2collateral (Renegade Krasis/Rite RagingStorm under actual proof), ZEROlosses/missing; runtime gameplay still gates final acceptance; pre3 mypy18935 CLOSED0 **571 modules PASS** after early11 errors and pre2 solePalmap annotation fixed; core69772 CLOSED0 **91PASS**; early Ruff appPASS and diffcheckPASS. Root20 source held: **36 focused including4 actual pending cold +121 related PASS**, with exact source destruction/host blink, prohibited cost, actual Spirit Flashback Pay3life, actual red-source type distinctions and Tuktuk indestructible/RIP/decline. Test PTYs all closed. Genuine Electryte native CR506.4b blocker status defect repaired by Flash with defaultFalse marker/is_blocking, exact relationship/status split, snapshots/privacy/native cleanup; actual Elec and cold marker proof pass; frontend92/buildPASS. Flash nineteen still reviewing parameterized Ward/Annihilator and Kaito613.6 actual cases before final acceptance; Neurok nohook.

Held39 streams: Counter15 **48 focus including5cold PASS**, related running; Temur15 current38focus+4critical PASS, extra/related running; Carpet13 **196 unique PASS**, all PTYs closed, native Shared face-down foreign land play/privacy fixed/proved. Steel twelve hooks installed, first7+Vazi/Sunken actual passes, Cache/Domri/Cave final runtime proofs active; notes/World excluded. Pal20 hooks installed, all branches in final gameplay/cold runs, no classification changes since scan; keep provisional until final allcanonical proof. Continue automatically; never stop at checkpoint.

Batch39: parent20 damage-history/receipt sequences RESERVED and RELEASED for implementation; plan/canonical/rulings read `/tmp/fyodor-damage-history39-*`, staged prototype `/tmp/damage_history_outcomes39.py`. All20 remainPARTIAL38. Six agents are researching next families read-only; each precise plan must be read/released before app hooks. Continue automatically until remaining cards are finished; do not stop at checkpoint.

## CHECKPOINT37 VERIFIED — BATCH38 ACTIVE (DO NOT STOP)

**28,910 FULL / 3,158 PARTIAL**, commanders **3,052/3,502**. **115 verified promotions =114 intended+1collateral Casting of Bones; ZERO FULL losses.** Inventory22113 CLOSED0 `/tmp/fyodor-thirtyseventh-inventory.json`; expected114 `/tmp/fyodor-thirtyseventh-expected.json`; diff/verifieddiff `/tmp/fyodor-thirtyseventh-{diff,verified-diff}.json`. CastingBones actualAura/opponentBear Murderdeath/privateactual3draw-subset +freshprocess nativechoice/history proof71834 CLOSED0 `/tmp/fyodor-casting-bones37-proof.log`; no appfix needed. Final554module mypy28989 CLOSED0 PASS; finalcore28145 CLOSED0 **91PASS**; fullappRuff/diffcheckPASS. Earliercore93690 CLOSED0 also91; pre3 fourFlashlocaltypeerrors fixedbeforefinalaudit. No37known semanticfailure.

Per-stream verifiedtests (not deduplicated globals): Root13+collateral **36focused incl6cold +135related +3Endure =174PASS**; Counter18 **51focus incl4cold+170related=221PASS**; Steel16 **45focused incl5cold PASS**; Pal15 **43focused incl5cold+61related=104PASS**; Temur16 **46focused+97related=143PASS**; Flash12 **26focused incl2cold+216related=242PASS**; Carpet24 **62own+63related=125PASS+1explicitZimoneskip**. Allown/central37sessionsclosed. Phantom FULLnotused: Zimone remainsPARTIAL for400.7j/overlap semantics; optionalVraska deferred. DragonGrip actualmana-window Ferocious source sacrifice bugfixed withserver-only exactOriginalOID timingauthorization onexisting paymentresume/ephemeralPlanlock, ordinaryzone/priority/prohibition/explicittimingchecks remain. NativeEndure Solemnity impossiblepayment bugprovedbefore/fixedafter. RootKrumar nestedactualCryptex self-payment provesreservedlife restored correctly. RuntimeoldCardInstance type forms are NONCOPIABLE beforeentry; actualMetamorph coldreplacementproof passes.

Batch38 provisional inventory CLOSED0: `/tmp/fyodor-thirtyeighth-inventory.json`, diff `/tmp/fyodor-thirtyeighth-diff.json`: EXACT117 intended promotions, zero FULL losses/unexpected/missing. Candidate **29,027 FULL /3,041 PARTIAL**, commanders3064/3502. Final gameplay still gates admission: Carpet DoctorIV exact all-controller subtype selector correction pending proof; Temur genuine cold616 queued-instruction fix plus older Benthic regression pending; Pal final multi-Thumb edges/related pending. Core91 CLOSED0; first final mypy562 PASS, final2 after runtime fixes active82769; Ruff app+root tests and gitdiff PASS. Root22 independent46 cases total expected (Counter24PASS, Flash19+2coldPASS plus corrected Blaze support rerunPASS), all sources held. Root related158+LiuBei91 PASS. No39 application edits yet; read-only plans active.

All seven streams RELEASED38: Parent22damage snapshots implemented, independent gameplay tests split between Flash/Counter; Counter15 prevention44 focused PASS; Flash12 type forms26 focused+153 related PASS, native CR208.3 normalization; Pal20 coin-group continuations (lethal Mana Clash saved continuation proved); Temur17 token outcomes, Carpet16 reveal/cast packets and Steel15 contextual mana all actual gameplay checks active. Intended117 core. Five Steel extras gated and unimplemented. Early central38 mypy active `/tmp/fyodor-thirtyeighth-early-mypy.log`; no38 inventory yet. Continue automatically; do not stop at checkpoint.

## BATCH37 ALL114 ADMITTED — FINAL TIMING EDGE / PROOFS ACTIVE

Expected114 `/tmp/fyodor-thirtyseventh-expected.json` all prior36PARTIAL. Focused canonical probe93277 CLOSED0 `/tmp/fyodor-thirtyseventh-intended-probe.log`: ALL114 FULL, no37inventory yet. Scope root13+Counter18+Steel16+Pal15+Temur16+Flash12+Carpet24. Zimone excluded honestly for unresolved400.7j sequential/replacement overlap; optionalVraska deferred. Root **35focused incl5cold +135related +3existingEndure =173uniquePASS**, all sessionsclosed, sourcesheld. Independent actual nested Krumar PayXlife +Cryptex evidence mana self-payment14130 CLOSED1 harness(auto solver cannot select chosen evidence source), corrected native SELFpay/resume26805 CLOSED0 `/tmp/fyodor-krumar37-native-payment2.log` proves evidence exiled once/unlock1/life37/endure3/history. ScopedRuffPASS; no rootappchanges.

Counter18 **51focused incl4cold+170related=221PASS**, sourceheld. Temur16 **46focused+97related=143PASS**, sourceheld. Steel16 allactualpositive pluscriticalbeneficiary/counter/damage/nestedGYCPS coldPASS; final45focusedmodule running, bothCryptolithfaces/interveningif actualPASS; sourceheld after registered mana_riders terminal restores original actor/reservedlife. Pal15 allpositive+4cold+nativeSuspend/DryadArbor PASS, but REAL DragonGrip timing recheck after sacrificing soleFerocious creature duringmana payment violates announcement-only ruling: owner fixing captured savedtimingauthorization; sourceNOTheld. Flash12 native noncopiableEntryCharacteristics allprovisionalpositive, War/Arbiter final3 harnessassertions corrected; types4narrowerrorsfixed; sourceheld pendingcold/lastcases. Carpet24 allactual24+canonical24PASS49run(oneZimoneskip), final13edge cases11PASS+2harness corrections running, sourceheld.

Core93690 CLOSED0 **91PASS** (preaudit). FullappRuffPASS; diffcheckPASS. Pre3mypy8824 CLOSED1 only4Flashlocaltypeinferenceerrors nowfixed; no final37mypy/inventory yet. Audit awaits Pal runtime announcementtimingfix then allsourcesstable. Counter helpedCarpet identify real selector key mana_value vs native mv; boundedleafcorrected, actualVow/Woodwurm reproofPASS.

38 read-onlyscouts active: parent22damage snapshots canonical/officialrulings READ andpreciseplan `/tmp/fyodor-damage-snapshots38-*`; Counter15conditional/staticprevention (CoverWinter excludesuntilcrossrecipientallocation/CPS; GuardDogs colorssnapresolution); Temur17exact-originaltoken outcomes +Grist/Nahiri extra printedlines. No38app/test changes. Do notstop atcheckpoint.

## BATCH37 IMPLEMENTATION / PROOFS ACTIVE — CHECKPOINT36 VERIFIED

Planned **115** =root13+Counter18+Steel16+Pal15+Temur16+Flash12+Carpet25; optional Vraska would make116 only if fully implemented. No37 inventory or promotion claim yet. Root13 all current canonicalFULL and **34 actual focused PASS incl5 fresh-process resumes**, `/tmp/fyodor-root37-final.log`6003 CLOSED0; sources held. Endure Solemnity impossiblecounter-choice genuine failure95441 CLOSED1 `/tmp/fyodor-endure37-before.log`, boundednativeforcedSpirit correction22469 CLOSED0 `/tmp/fyodor-endure37-after.log`, existingEndure3PASS82278 CLOSED0. Rootrelated64436 CLOSED1 **134PASS +1obsolete Springjack manual assertion**, ownerSteel willupdateafteractualGoatproof; no rootsemanticfailure. FullappRuff and diffcheck PASS after37sharedhooks sofar. Pre-mypy22485 CLOSED1 onlyCounter4+Steel1 typingerrors, fixedbyowners; pre2mypy78823 ACTIVE. Core93690 ACTIVE; no37 frontendchanges requiring rebuild.

Counter18 allactualpositives,45focused+4coldPASS, finaledges/related pending, source stable. Temur16 sourceheld: **33focused+4critical PASS**, moreedges/related running. Steel16 allcanonicalFULL, actualfirst11+remaining5tests active, true manaabilityclassification+immediateCPS/activationfacts no solverrewrite. Pal15 first7 mostlyactualpassed, remaining8 typed entrycounter/timing costs active. Flash12 typednoncopiable EntryCharacteristics model/prospective/nativeentry wiring active, no copyrecipeabuse;36final355selectedPASS+nativeprotectorproofallclosed. Carpet25 leafintegrated22FULL, Reason/Corpse adjustments, Zimone400.7j actual-public-move sequencing explicitlyunderreview, allactualpositiveworkactive.

Parent38 read-only reserved22 damage snapshot compositions `/tmp/fyodor-damage-snapshots38-cards.json`, officialrulingsfetch14057 running, no38source edits. Never stop at checkpoint; continue cards until done.

## CHECKPOINT36 VERIFIED — BATCH37 ACTIVE (DO NOT STOP)

**28,795 FULL / 3,273 PARTIAL**, commanders **3,039/3,502**. Exactly **77 verified intended promotions**, ZERO FULL losses, ZERO unexpected promotions. Inventory62826 CLOSED0 `/tmp/fyodor-thirtysixth-inventory.json`; expected77 `/tmp/fyodor-thirtysixth-expected.json`; diff and verified diff `/tmp/fyodor-thirtysixth-{diff,verified-diff}.json`. All546 modules pass final mypy53782 CLOSED0; core82242 CLOSED0 **91PASS**; frontend92PASS/buildPASS; full app Ruff/diffcheckPASS. All77 have actual canonical gameplay positives and boundaries. Flash combined354 selected regressions remain active and loaded before37 edits; own48 already verified. Carpet finalCall11PASS; Temur34focused+66relatedPASS. Root related152PASS. No outstanding36 known semantic failure.

All six agents RELEASED37 immediately: Counter18 native timed prevention scopes; Steel16 true mana-ability side effects/immediate continuations; Pal15 conditional/next-spell timing; Temur16 conditional become-copy (bounded Hall EOT global legend exemption approved); Flash12–15 native CR611.2e reentry-characteristic modifiers; Carpet25 qualified-library/tutor continuations. Parent13 activated discard/counter outcomes canonical/rulings/plan `/tmp/fyodor-activated-outcomes37-*`, fixture prepared. No37 central checks started. Preserve source ordering/defaults and exact objects; no stopping after checkpoint.

## BATCH36 AUDIT ACTIVE — CHECKPOINT35 REMAINS VERIFIED

Expected **77** exact prior-PARTIAL names: `/tmp/fyodor-thirtysixth-expected.json`. All imported application sources held while central inventory62826 runs `/tmp/fyodor-thirtysixth-inventory.json`; no36 promotion count yet. Final mypy53782 active; pre2 found only one optional ObjectRef narrowing in CallKindred, fixed annotation-only. Full app Ruff and diff check PASS. Core82242 CLOSED0 **91PASS**. Frontend build52818 CLOSED0 and tests44286 CLOSED0 **92PASS**; targetless attackers now remain visibly attacking and available in block/stop-attack menus, without drawing an arrow to a departed target.

Root13 split for speed: parent4 native qualified look **16PASS incl4cold**, source held, related16655 CLOSED0 **152PASS**; Steel5 root extras (GreenSun/Bounty/Wakanda14, Biblioplex/Delver19); Pal3 root extras (Whisk/Break14, Auditor10); Carpet1 CallKindred initial8PASS expanded11 active. Parent Pest layout predicate uses physical layout rather than image availability; transform/MDFC/meld positive, split/Adventure negative. Mantle any-card Kindred and killed-attacker LKI/cold positive. Radagast self-token positive, other token ignored. Lumarets gained-life not net-life positive.

Counter13 **54focused+206related PASS**, fivecold, sources held. Steel core15 plus root5 **79focused+54related PASS**, eightcold, sources held. Pal core4 plus root3 **37focused+193related PASS**, sixcold, sources held. Carpet core10 **32focused+162related PASS**, plus rootCallKindred8initial/11expanded, held. Flash core12 and bounded CR506.4c/508.5 targetless-combat foundation: core31+targetless17 expected48 own, selected354 combined still running, sources held. Temur10 **32focused PASS** plus previous copy-source36 regressions; finalRoom/Jelly edges/related running, held. Prior34 DinoDNA runtime correction explicitly replaces Artifact with Creature where Oracle says 'Dinosaur creature'; subtype-only Sauron/Croaking retain Artifact; three actual type cases and36 regressions PASS. These totals are per-stream, not deduplicated global totals.

Batch37 read-only scouts: Counter18 timed prevention scopes, Steel mana side-effects (planpending), Pal15 conditional flash permissions, Temur conditional become-copy, parent13 activated discard/counter outcomes canonical/rulings/probes. No37 imported edits before audit release. Continue automatically; never stop at checkpoint.

## CHECKPOINT35 VERIFIED — BATCH36 ACTIVE (DO NOT STOP)

**28,718 FULL / 3,350 PARTIAL**, commanders**3,035/3,502**. **100 verified promotions =91 intended +9 collateral; ZERO FULL losses.** Inventory8030 CLOSED0 `/tmp/fyodor-thirtyfifth-inventory.json`; diff/verifieddiff `/tmp/fyodor-thirtyfifth-{diff,verified-diff}.json`; expected91 `/tmp/fyodor-thirtyfifth-expected.json`. All9 unexpected cards have actual canonical gameplay/cold/replay evidence, no app changes: Hammer/Barrage9; VoidMaw4; Roads3; School/Whiteout4; Spiritualize9; Paladin/Seasinger12 =41unique collateral cases. Manual Island move did not prove Seasinger state trigger; actual Boomerang does, no runtimefix.

Core68969 CLOSED0 **91PASS**; finalmypy23295 CLOSED0 **534modulesPASS**; fullappRuffPASS; diffcheckPASS. Premypy50864 CLOSED1 eight narrow types fixed; pre2 67933 CLOSED1 two Pal locals fixed; no outstanding35typefailure. Root14 60focused (26parent+14Counterupkeep+5Counteredges+15FlashHans) +168relatedPASS; Counter11 162own/relatedPASS; Steel18 58focused+104relatedPASS; Flash10 36own+130related+44legacyattackingPASS plusHans15(rootcount); Carpet14 46own+Roads3=49PASS; Pal14 33ownPASS; Temur10 33own+94relatedPASS. Totals are perstream, not a deduplicated global sum. Root TimeLord native common-type failure proved/fixed with CR205.3m lexer (one subtype), all selectors/oldreveals regressionsPASS.

All six released36 now: Counter13bound-subset choices; Steel15actual-spent-mana outcomes (Snow/Vazi extras onlysound; Abby deferred); Pal4as-played land/splice facts (SearchCity/Minamo explicitlycontinued); Flash12defender-relative effects (Drana optional; KamiWarCounterreserved); Carpet10controller/land-compensation tutors+Transmute (Oath/Hibernation explicitgates deferred); Temur10native token-source family drafting, with prior34DinoDNA explicitCreature exception reviewed via actualMemnite before/after ifgenuine. Parent13qualifiedprivate-look plan/data/rulings READ `/tmp/fyodor-qualified-look36-*`; new `qualified_look_outcomes.py` drafted UNHOOKED with4modes, no36FULL claim. Need double-faced-card selector predicate inclmeld perCR712.1 (DBdouble_facedFalseformeld), not an invented ignored extra. No36audit yet.

Persistent user goal allremainingcards, offlineimporteddeckcollection preserved/coretestsPASS. Continue autonomously; no confirmations, no checkpoint final responses. All changes shared/uncommitted; no push/deploy/commit. Future review must compare against verified35 inventory and prove collateral, not merely parse.

## BATCH35 ALL SOURCES HELD — INVENTORY8030 RUNNING

Planned91 exact names `/tmp/fyodor-thirtyfifth-expected.json`, all were34PARTIAL and targetedcurrentFULL. All91 actualcanonical positive effects confirmed across streams; source frozen including Pal14 finalHelix/Kotose and both new callbackcoldproofs (legacypubliccastnames, >128Scalpelexis continuation). Checkpoint34 remains verified **28,618FULL/3,450PARTIAL** until35inventory/diff reviewed.

Core68969 CLOSED0 **91PASS**. Fullmypy23295 RUNNING `/tmp/fyodor-thirtyfifth-final-mypy.log`; priorpre2 ONLY2 Pal typingerrors fixedbeforefinal. FinalfullappRuffPASS `/tmp/fyodor-thirtyfifth-final-ruff.log`; diffcheckPASS. Inventory8030 RUNNING `/tmp/fyodor-thirtyfifth-inventory.json` with-j2. No36imported edits until release. Test-only finalown/related runs finish while agents prepare36read-only.

Root14 focused **60** unique =26parent +14CounterParox/Marrow +5Counteredges +15FlashHans; parentrelated168PASS. Flash family36+related130PASS; Hans sourcecompatibility extra regressionfinishing. Temur31+2nocost=33focused +94relatedPASS; final33consolidationrunning. Steel18 allpositive +12boundaries +4cold +104relatedPASS, sourceheld. Counter11 162focused/relatedPASS. Carpet14 allpositive/Agentcombinedpublicprivate+coldcritical proofs pass with finaltestdriving correctionspending; holdackrequested. Pal14 consolidation33running; no genuine appbug remainsknown. SearchCity and Minamo stayPARTIAL with concrete futurefoundations.

Parent36 plan `/tmp/fyodor-qualified-look36-plan.md` plus13canonical/fullofficialrulings READ; excludesRuno/DoorsDurin/FisherTalent for distinct gaps. Counter36 boundsubset13 proposal; Steel36 spent-mana15+boundedSnow/Vazi extras; otherworkers36read-only. Continue automatically once verified, never stop at checkpoint.

## BATCH35 ALL91 ADMITTED / FINAL PROOFS — CENTRAL CORE RUNNING

Expected91 exact baseline34PARTIAL names `/tmp/fyodor-thirtyfifth-expected.json`; all91 targetedcanonicalFULL probe22152 CLOSED0. No35inventory yet; Pal finalHelix/Kotose gameplay/sourcehold pending. Scope isroot14+Counter11+Steel18+Flash10+Carpet14+Pal14+Temur10. Pal keeps SearchCity/Minamo PARTIAL for genuine land-play-event/splice-provenance foundations; queuedfor36, not abandoned.

Root14 verified focused:26parentactual gameplay (25fourth99486CLOSED0 +TimeLordafter56840CLOSED0), CounterParox/Marrow14incl2cold, Counterparentedges5, FlashHans13inclcold/bothblinks/counters/God/Torpor =58 unique current focused cases. Parent related34220 CLOSED0 all168PASS (selectors1/2, root33reveal, root34snapshots, Abundance). First TimeLord proof22356 CLOSED1 genuine CR205.3m split-type bug; boundedregexfix passed actualTenthDoctor→Master common-type return. Root callbacks are coldregistered and tested; sources held.

Counter11:162own/relatedPASS, next36read-only. Steel18:allpositive +12critical +4cold +104related PASS, sourceheld,36planning. Flash10:36finalownPASS; Hans13PASS; related143 had141PASS+2 obsolete PARTIAL assertions, correctedexpectations rerunning, no runtimefix pending. Carpet14:all actualpositive, critical37 driving corrections finishing; sourceheldinitial. Pal14:12actualpositive, final2active, two pre2 typingerrors fixing. Temur10:31focusedPASS; paidcopy regressions stillrunningCPUactive (existing100 sequentialcasts/history stress), nofailure/sourceheld.

Central35core68969 RUNNING `/tmp/fyodor-thirtyfifth-core.log`; fullappRuffPASS `/tmp/fyodor-thirtyfifth-ruff.log`; diffcheckPASS. Premypy50864 CLOSED1 eight errors fixed; pre2mypy67933 CLOSED1 ONLY2 Pal name_relation_continuations list/set/Optional inference, owner notified, other533modulesclean. No final35mypy/inventory yet. Parent36reserved13qualified look cards `/tmp/fyodor-qualified-look36-cards.json`, rulingsfetch72105 pending; no36app/test edits. Keep working, do not stop after audit.

## BATCH35 IMPLEMENTATION / PROOFS ACTIVE — CHECKPOINT34 REMAINS VERIFIED BASELINE

Planned92 =root14 (including three delegated to existing agents) +Counter11 +Steel18 +Flash10 +Carpet14 +Pal15 (Minamo excluded honestly for splice provenance) +Temur10. No35inventory/promotion claim yet. Root native own11 have25 unique actual positive/negative/cold cases PASS; additional actual Heirloom Time Lord common-type counterexample FAILED before bounded CR205.3m type-line fix, then PASSED. `parse_type_line` now keeps "Time Lord" as ONE subtype instead of bogus "Time"/"Lord". Counter owns Paroxysm/Marrow14PASS incl2cold +parentedge5PASS (Wings actualLKI/Fury decline+prohibited/Amplifire emptyexhausted); Flash Hans fiveproofs active, optin native defenderPW choice+true reflexiveentry fight, source-preserving exactpairs. Parent callbacks coldtested for Kaboom targetAPNAP/player-PW ordering. Root oldreveal/selector regression suite active session34220, `/tmp/fyodor-root35-related.log`.

Counter11:162 focused/relatedPASS, sourceheld. Flash10:36finalownPASS after genuine603.7c exactbound subjecttype-change fix (sameobject becomesForest whiledamageabilitypending); Hans separate rootproofsactive. Steel18:all actualpositive, final12boundaryPASS,4coldactive; sourceheld. Carpet14:allpositive, finalcritical37 correctiontests/Agent privacy edges active; sourceinitialheld. Pal15:7actualpositive, remaining8active; Minamo preservedPARTIAL. Temur10:30focused unique includingall3Spellbookrows/fixedcost additionalcostX0+privatecold; sourceheld, relatedrunning. Pre35mypy50864 CLOSED1 eight narrow typing diagnostics in5files; owners fixed, finalrerun later whenallimports stable. No35centralcore/inventory yet.

Sixagent workflow continues; finished workers prepare36read-only while current auditwork proceeds. Do not stop at a checkpoint. All edits remain in shared uncommitted working tree; no push/deploy/commit.

## CHECKPOINT34 VERIFIED — BATCH35 ACTIVE (DO NOT STOP)

**28,618 FULL / 3,450 PARTIAL**, commanders**3,026/3,502**. **96 verified promotions =95 intended +The Princess Takes Flight collateral; ZERO FULL losses.** Inventory84007 CLOSED0 `/tmp/fyodor-thirtyfourth-inventory.json`; expected95 `/tmp/fyodor-thirtyfourth-expected.json`; verified diff `/tmp/fyodor-thirtyfourth-verified-diff.json`. Princess actualall3chapters/ownerreturn/coldClone/exactpool/sourceleft:4PASS. Root11:43actualpositive/cold/replay/privacy/replacement/sourcecopy proofs. Counter9:89; Steel16:44own+101related; Flash10:35own+150related; Carpet15:43own+101related; Pal20:61own+251related; Temur14:33own+95related. Counts are distinct within each stream, not a global deduplicated total.

Central core63322 CLOSED0 all91PASS; mypyfinal2 93367 CLOSED0 all523modulesPASS; fullappRuffPASS; diffcheckPASS. Late genuine Pitchstone Wall declined-madness CR400.7k fix was applied after inventory: native exact public transition mapping +opt-in follower, no parser/classification change and no global target-identity relaxation;4actual/cold/acceptcast/newOID proofs PASS. **Post-madness core8975 CLOSED0 all91PASS.** Scoped typecheck of touched34roots clean; seven diagnostics in concurrently active35modules are owned and will be fixed in35audit. No claim that unfinished35tree typechecks yet.

All six subagents released35 implementation, root14reveal consequences active. Root plan `/tmp/fyodor-reveal-consequences35-plan.md`; canonical/rulings READ; firstMatter/Bronco/Raider positives4PASS +Cagefailed-entry→hand1PASS. Counter11nontarget choices; Steel18discardhistory/optionalextras; Flash10bounddelayed watches; Carpet14orderedtutor/outcomecontinuations; Pal16name-relations with explicit architectural gates; Temur10native copied-card resolution recipes. Planned scopes are not promises of FULL without actual effects/boundaries. Parent centralizes inventory/mypy/core when sources stable. Do not stop at this checkpoint; user explicitly asks to continue until cards are done.

## BATCH34 SOURCE FROZEN — CENTRAL INVENTORY RUNNING

All95 intended cards have native positive gameplay evidence; all seven implementation streams are source-held. `/tmp/fyodor-thirtyfourth-inventory.json` audit session84007 RUNNING against verified33. Core63322 CLOSED0 all91PASS; final2mypy93367 CLOSED0 all523modulesPASS; fullappRuffPASS; diffcheckPASS. Earlierfinalmypy25872 CLOSED1 three type-only localname errors subsequently fixed. No card count promotion claimed before inventory. Temur14 accepted finalcritical5PASS incl actual animatedAura dies→LKIcopy→cold legalhost choice; replay test's direct propertymutation fixed to recorded nativeuntap, not runtime relaxation. Its finalfullowned test-only run continues; priorrelated95PASS+foundation2PASS. Root43actual proofs verified. Allworkers prepare35read-only while audit runs. Do not stop after checkpoint34.

## BATCH34 INTEGRATION — 95 intended promotions, not yet inventory-verified

Checkpoint33 remains the verified baseline: **28,522 FULL / 3,546 PARTIAL**, commanders3,015/3,502, no FULL losses. All six subagents continue; five source families and parent reveal11 are held. The token-copy family is completing one native Aura-LKI entry edge before central inventory. Expected95 exact names: `/tmp/fyodor-thirtyfourth-expected.json`; every intended card was PARTIAL in33.

Parent11 native positive gameplay + cold/privacy/no-match/X0/hybrid/Phyrexian/split Chroma + replaceable Candles draw:35 unique cases verified in focused runs, plus Counter's4 native Naya cast/copy/reincarnation/replacement proofs and Steel's4 native Cage/Grist entry proofs =43. Reveal doc: `docs/research/reveal-snapshots.md`. Source module `backend/app/rules/reveal_snapshots.py`; all new effects use existing native continuations.

Counter9:89 unique suspend proofs; Steel16:40own+101related; Flash10:35own, related running; Carpet15:43own+101related; Pal20:61own+251related; Temur14 final source edge/test work active. Counts are gameplay evidence, not a substitute for central inventory.

Central core `/tmp/fyodor-thirtyfourth-core.log` session63322 RUNNING; pre-mypy67457 CLOSED1 (12 annotations in3modules, all fixed); final mypy `/tmp/fyodor-thirtyfourth-final-mypy.log` session25872 RUNNING; full app Ruff `/tmp/fyodor-thirtyfourth-ruff.log` PASS; diffcheck PASS. No34 inventory started yet. Related/extra suites are restrained for CPU; workers already prepare35 read-only so verification does not stop forward progress. Do not end at this checkpoint.

# Current state — handoff for the next session

## CHECKPOINT33 VERIFIED — BATCH34 ACTIVE (DO NOT STOP)

28,522FULL /3,546PARTIAL, commanders3015/3502. VERIFIED95promotions =93intended
+SmirkingSpelljacker7native/cold/replayPASS +You'veBeenCaughtStealing14native/
cold/privacyPASS. ZERO FULLlosses. `/tmp/fyodor-thirtythird-inventory.json` valid
finalsource, `/tmp/fyodor-thirtythird-verified-diff.json`; noappbehaviorchanges
afterauditcut, onlyFlashlambda annotation→typedfunction equivalentmapping.
Inventory83855/core42159 CLOSED0(core91). Finalmypy66441 CLOSED0:513PASS.
Initialmypy14999 CLOSED1solelambda corrected, pre30236 CLOSED1six3filesfixed.
FinalRuff/diffPASS. ALL33central/root sessionsCLOSED. No known33pendingbugs.
Batch34 ALL SIX RELEASED/RUNNING confirmed collaboration.list_agents. NO34audit.
RootELEVEN reveal `/tmp/fyodor-reveal-snapshots34-plan.md`, canonical -cards.json,
officialWotcrulings -rulings.json (READ). No34rootapp/testedits yet, startnow.
CounterNINE suspend-grants (FaceBoe excludedseparatefoundation); Steelhidden-card/
discardSIXTEEN (Devourer/Curie nativeboundedextras); FlashattackdestinationsTEN
withgenuine independentrequirementmultiplicity508.1dfix (Bident+Incite+Arbiter
actualwrongacceptedbaselineproof); Carpetattachedrelative tutorsFIFTEEN
`/tmp/qualified-tutor34-plan.md`; PalnameequivalenceTWENTY (+TwinningGlass iff
boundedCastNote snapshot), owns effects._search_matches matching; Temurcopyrecipe
FOURTEEN inclgenuineAura-token-hostsupport nofakebroadFULL. Planned95core+1optional.
All34plans/canonical/officialrulings in/tmp; source dependencies BEFOREruntimehooks,
actualPOSITIVEeffect everycard/cold/exactOID/owner-vs-controller/privacy required.
Do notredo setup skill/cloudbootstrap (alreadycompleted). Preservehugeexistingtree,
no commits/push/deploy. ContinueALLremainingpartial cards; no checkpointfinal.

## BATCH33 AUDIT COMPLETE — TWO COLLATERAL GAMEPLAY CHECKS ACTIVE

Inventory83855 CLOSED0 all93intended +SmirkingSpelljacker/You'veBeenCaughtStealing
=95promotions; 28,522FULL/3546PARTIAL; commanders3015; ZEROpreviousFULLlosses.
`/tmp/fyodor-thirtythird-{inventory,diff}.json`. Core42159 CLOSED0 91PASS.
Initialmypy14999 CLOSED1 soleFlashlambda infererror, type-onlyfunctionrepair;
FINALmypy66441 CLOSED0:513modulesPASS. FinalappRuff/diffPASS. ALLcentralCLOSED.
Sourcehold while Temur verifiesSmirkingSpelljacker and Pal verifiesYou'veBeenCaught
Stealingactualnativeproofs/cold/edges; do notcount95verifiedbeforebothdone. No other
known33bugs. Ifnobehaviorfixneeded, inventoryvalidaftertype-onlylambda repair.
Root272,Counter41+90+130+41,Steel121,Flash187,Carpet187(finalcleancombined incl
71own18cardpositives+61qualified32repair+55priorsearch),Pal152,Temur149 allPASS.
Next34READONLYplans active /tmp ONLY: RootELEVEN reveal-snapshots34-plan.md+
-cards.json+-rulings.json (officialWotc commentsREAD; all11genuinePARTIAL; Goblin
MachinistalreadyFULL32 removedfrompromotionlist, keptreferenceonly). Root34list
TrepanationBlade/GoblinCharbelcher/CalibratedBlast/YunaWhistle/CerebralEruption/
SanityGrinding/NayaSoulbeast/GamePreserve/ImpromptuRaid/ThoughtDissector/CandlesLeng.
Steelhidden-card cost/discard16 planpreparing; FlashattackdestinationsTEN; Temurcopy
recipe14 (Aura-copy genuinegapmustnativehonest), Palname-equivalence20+optional
TwinningGlass; Counteradjacentsuspendgrantnext; Carpetnewtutorqualifiersscout.
No34repoedits beforeparentrelease. ContinueALLpartialautomation, no checkpointfinal.

## BATCH33 CENTRAL AUDIT ACTIVE — ALL APP SOURCES FROZEN

Expected93 genuine32baselinePARTIAL saved `/tmp/fyodor-thirtythird-expected.json`:
Root12+Counter10+Steel15+Flash12+Carpet18+Pal14+Temur12. ALL93 actualpositive
canonical effects pass; boundaries/cold/native proofs included. Sourcehold!
Inventory83855 -j2 `/tmp/fyodor-thirtythird-inventory.{json,log}` ACTIVE;
finalmypy14999 `/tmp/fyodor-thirtythird-mypy.log` ACTIVE; core42159
`/tmp/fyodor-thirtythird-core.log` ACTIVE; appRuffPASS/diffPASS.
Pre-mypy30236 CLOSED1:6errors3files, all corrected (rootdynamickwargs→explicit
Selector; Temurtuple(parse_abilities); SteeloptionalresumeNoneguard).513modules.
Root12 fullyimplemented:37own+235related=272uniquePASS. Freshprivacy53=root37+
Abundance16; actual before3privacyfail→afterall16PASS. NEW native orderedlib
resume_order_library hidesexistingrevealrightsBEFOREprivateMove (randomalreadydid).
Newleaf /backend/app/rules/reveal_outcomes.py; tests/fixtures sameuniquename;
native _first_match nowplan.ch+source (Gristlibrary) notrawchars; MindGrind exact
positiveXdefinitionmin mergedwholeSpell+paid/freepreflight guards; no newcallbacks.
Ownlabels logs `/tmp/fyodor-root33-*`; ALLroot sessionsCLOSED exceptcentral.
Rootinitial3350 CLOSED1 missingtestManaVault;77472 CLOSED1 missing2supports,
Gristderivedfailfixed, exploratoryLittleGirlfractionalfailoutsideCommanderinventory
removedwithoutclaimingfunnycardsupport.52776 CLOSED0:27,54415 CLOSED1 twoharness
(set_prefs hold_priority notCastSpellflag; moremanaX30);54187 CLOSED0:31.
90844 CLOSED1 realorderedlibprivacy;45437/15659 CLOSED0:36 afterhelpercleanup;
42332 CLOSED0:1actualdamage-replacementprivacy;75045 CLOSED0:235related;
91672 CLOSED1 3genuineoldAbundanceprivacy→6686 CLOSED0 fresh53fix;30236pretypeCLOSED1.
Others33: Steel15 45+76=121PASS (Soldevi existing sacrificed_mv +exactORcost
Creature/controllerfiltersINEACHbranch; no manasolver). Pal14 45+107=152PASS,
Abstruse honestlyPARTIAL; contextualShadowUrchin die-counterguard. Temur12
31+118=149PASS, realtransformotherface/linksource/costpropagation/Urnselfsacfix.
Flash12 41+146=187PASS, native target@tNoffsetrenumber/dealtrefnamespaces fixed.
Carpet18 67own+relatedfinalrunning plus6CR701.23h repairs prior32Firemind/Verdant:
ONEsearch event/sameoriginalMindcensortop4/capturedAgentchooser acrossliteral
moves+nativeCPS (coldsecondquery). Counter10 41focusfinalrunning +90legacy+
130counterrelated; Kalain stale negative alreadyFULL32 and nativebatch25proof,
exact obsoleteprobeexcluded+own positivesrerun; newtop-levelsuspend_object explicit
None for BOTH unrelatedfreecastcreators, absent-onlylegacyfallback. No schema/CPSstage.
All sixnext34read-onlyplans canproceed, NO34repoedits beforeauditcut/verification.
ContinueALLpartials; no checkpointfinal or permissionquestion.

## CHECKPOINT32 VERIFIED — BATCH33 ACTIVE (DO NOT STOP)

28,427FULL /3,641PARTIAL; commanders3009/3502. VERIFIED74promotions:
72intended +RootcoilCreeper/SeizeStorm TENcanonicalcoldPASS. ZERO FULLlosses.
Finaltruth `/tmp/fyodor-thirtysecond-verified-{inventory,diff}.json` exact74,
nochangesfrominitial. Inventory88903 CLOSED0, mypy9909 CLOSED0:506PASS,
core81503 CLOSED0:91PASS, verifiedRuff/diffPASS. All32central/root sessionsCLOSED.
Prior32initial52046/final27032 CLOSED0; initialfinal54826 andpostfix73720mypy
CLOSED0. LatestsourceincludesREAL fixes stolen-source omitted-underYOU110.2a and
SecretSalvage standardref: namespacing (bareqs_name lostto l0_qs_name); all14
Carpet positiveactualeffects55focus+195related+4entry+3morph=257PASS.
Root3 219PASS +Steel12/delegated3 163 +Counter11 381 +Pal13 111 +Flash5 142
+Temur11 154 +Carpet14 257 +Countercollateral2 10. No FULL-loss regressions.
ALL SIX BATCH33 RELEASED app/test editsauthorized, preserving shared tree:
ROOT12reveal `/tmp/fyodor-reveal-outcomes33-plan.md` canonical sibling-cards.json,
stagedleaf `/tmp/fyodor-reveal_outcomes33.py` (12parse branches,7runtimehelpers,
NOT YET installed/tested; mindGrindstillneedsnative spellx_min guard).
CounterTEN suspended `/tmp/suspended-counter-ten-plan.txt`; SteelcostFOURTEEN
(core12+Agency/Adipose; Soldevi deferredunlesshonestnative); Flashdeclaration11–12;
Carpetconditional-searchEIGHTEEN (AnchorcededSteel); Palexilepermissions14core
(optionalAbstruseonlyifrestrictedcolorlessnativebounded); Temurlinkedaggregates12
`/tmp/fyodor-linked-aggregates33-plan.md` (actualreleasefollowup sent afterfinal).
Nexttotal91core (+Aggravate/Abstruse optional). No33centralinventory yet.
Rootchanges source dependencies BEFOREhooks; explicitrefs use standardref: and
runtime descriptor e.as/bind/verdict rather than hardcoded names; scripts namespaces
spell/modalbindings. ActualPOSITIVEeffect EVERYcard, noflags-only/failfind-onlytests.
Continue untilallpartialcardscomplete, no checkpointfinal/userconfirmation.

## BATCH32 FINAL AUDITS PASS — SECRET SALVAGE REAL REPAIR PENDING

Finalinventory27032 CLOSED0 same74promos ZEROchanges/losses (28,427/3641,
commanders3009) `/tmp/fyodor-thirtysecond-final-{inventory,diff}.json`.
Postfixmypy73720 CLOSED0:506PASS. Core91/appRuff/diffPASS. Countercollateral
Rootcoil/Seize TENactual/coldPASS, noappchanges.
BUT Carpet strengthening justfound REAL falseFULL SecretSalvage: positive
same-name library matches empty despite allowed-name options. Suspect explicit
binding renamed by scripts while selector name_in ref unchanged. RootAUTHORIZED
bounded exactbindingrepair+positiveMULTIPLEfound/negativeproofs and all14actual
positive outcomes. Carpet implementing NOW; otherallappheld. Do notclaimbatch
verified or release33untilfixedandfinalinventorychecked ifgrammar/bindingchanges.
All six33 read-onlyplans ready exceptTemur ongoing; root draft7pureparsers at
`/tmp/fyodor-reveal_outcomes33.py`, NOrepo33app/testedits. Nextroot12canonical
`/tmp/fyodor-reveal-outcomes33-cards.json`. Keepworking, no checkpointfinal.

## BATCH32 INITIAL AUDIT COMPLETE — FINAL/COLLATERAL VALIDATION ACTIVE

Initial inventory52046 CLOSED0:28,427FULL/3,641PARTIAL, commanders3009.
All72expectedpromoted +TWOcollateral RootcoilCreeper/SeizeStorm; ZERO FULLlosses.
`/tmp/fyodor-thirtysecond-{inventory,diff}.json`. Counter verifyingbothcollateral
actualnativegameplay beforeclaim. Core81503 CLOSED0:91PASS. Finalmypy54826
CLOSED0:506PASS. Ruff/diffPASS. Temur latebounded genuine110.2a default-control
repair in exiled_with.py AFTER initialcut: omitted-under means YOU; explicitowner
preserved. Actual stolenUnderworld returnproof5PASS plusownerregressionsrunning.
FINALinventory27032 `/tmp/fyodor-thirtysecond-final-inventory.{json,log}` RUNNING;
postfixmypy73720 `/tmp/fyodor-thirtysecond-postfix-mypy.log` RUNNING. Allappheld.
Root32 alltestsessions CLOSED (40496initial1 harness APIerror,44965corrected0;
80501cold0;95542related1 obsoletewrongexilezone then60011same1;59273final16PASS0).
Root203related +16finalcanonical=219uniquePASS. Allrealfixtures spellingcorrected.
Do not release33 appuntilfinalinventory+collateral+postfixtypeverified. Continue!

## CHECKPOINT31 VERIFIED — BATCH32 ACTIVE (DO NOT STOP)

28,353 FULL / 3,715 PARTIAL; commanders 3,006/3,502. Verified51 promotions
(39 intended +12 collateral), ZERO FULL losses. Final inventory/diff:
`/tmp/fyodor-thirtyfirst-final-{inventory,diff}.json`. Full mypy498 modules,
core91, app Ruff and diff-check PASS. All31 audit sessions closed.
Batch32 targets72 across root7 + Counter10 + Carpet14 + Temur11 + Pal13 +
Flash5 + Steel12. All six agents actively implementing/testing. Root delegated
Harvest/Arcanix/Zimone to Steel and Ashling to Counter after their initial
scopes froze; root implements TunnelVision/Mindblaze/ScryingGlass.
CENTRAL32 ACTIVE, ALL APP SOURCES FROZEN: inventory52046 -j2
`/tmp/fyodor-thirtysecond-inventory.{json,log}`; final mypy54826 CLOSED0,
506modules PASS `/tmp/fyodor-thirtysecond-final-mypy.log`; core81503 still active
`/tmp/fyodor-thirtysecond-core.log`; app Ruff PASS. Expected72 saved
`/tmp/fyodor-thirtysecond-expected.json`. Initial/pre-mypy56352 CLOSED1 sole
Pal annotation error repaired before finalaudit. Do not conflate pendinginventory
with verifiedcompletion. Root3 16+203=219PASS, Steel12+delegated3 163PASS,
Counter10+Ashling 381PASS, Pal13 111PASS, Flash5 142PASS, Temur11 152+last
controltest running, Carpet14 last52+relatedrunning (prior47+criticalguard5PASS).
Critical32 genuine corrections: Clarion/Doubling eachONEsearch per officialruling;
Doubling0creatures still maysearch and shuffles; attachments.enter prospective
rejectInstant/Sorcery (Illusion//Reality cannotenter) preservingmanifest/backfaces.
Read-only33 plans: Rootrevealoutcomes12 (Genesis replacesEye), Steelcost15,
Countersuspend10, Flashdeclaration11–12, Carpet/Pal/Temur planning. NO33app edits
authorized until32auditcut complete. User says finishALL, no checkpoint final.
User priority: speed, six subagents, continue all remaining partials, no checkpoint stop.


## CHECKPOINT30 VERIFIED — BATCH31 ACTIVE (DO NOT STOP)

LATEST31: Expected39saved `/tmp/fyodor-thirtyfirst-expected.json` =RootSIX,
Counter5,Carpet7,Temur5,Flash5,Pal6,Steel5. RootaddedSelf-Destruct parserONLY
native2targetgroups distinct_from0+nativewith_next simultaneousdamage;21ownPASS
(original17+4Selfcases, strengthenedactualAjaniPridemate verifiesonegainLifeevent),
86unique relatedPASS =>107root31scoped. Allroot31sessionsCLOSED incl3965edges4PASS.
RootsourceFINAL/FREEZEREADY, no new schema/runtime/callback. Docrootresearchcreature-
damage-followups.md updatedsix. Counter144,Temur61verified31; Flash28ownverified
andrelatedrunning (newsummarytypedlistfixlanded), Pal33finalrunning/FREEZEREADY,
Carpet7actual32casespassed+oneGuidelighttest-onlymanacorrection nowrerun;
Rite/grandeur/decknamedliteralreadersrestoredcanonicalFULL andregressionsrunning.
Steel31mana-delayed5 IMPLEMENTING newtypedManaAbility.delayed_effects bridgednative
create+Yunacountertransfernormalization/SolarSunburstgrant/BrassX/Rainbowdelayedcontrol.
No31CENTRALAUDITstarted, awaitSteel5initialsourcefreeze. Othersholdsource.
Root32nextnotstarted;Counter32Suspend5andcost8read-onlyplans,Temur32linkedreturn10scout.


30FINAL VERIFIED **28,302 FULL / 3,766 PARTIAL**, commanders3002/3502.
39promotions=37expected+AmassComponents+ErrandRiderGondor; ZERO FULLloss.
Inv6779/typefinal17504/core98524 allCLOSED0;492modulesPASS/91corePASS/RuffdiffPASS.
Postcriticalfix scopedmypy50795 CLOSED0 casting/special_payment_tails/view/statics.
Steelall33canonicalcasesPASSincl TRUEfreshcoldcallback exit0 log
`/tmp/fyodor-activated-copy-cold-verified.log`; prior160relevantPASS. Dynaheirinfo
fallback exact/7cyclingedgespassed, nofurther30productionissues. FlashGodhunter6
fixactualPASS/45ownallgreen. Palcollateral+plaincoldview45PASS. Expected/diffjson
/tmp/fyodor-thirtieth-{expected,diff}.json (2unexpectednowcanonicalproven).
Thirtyproductionfixesmadeafterinventoryruntimeonly leaveexactclassifications.
Useralreadytold28302/3766verified. All31workcontinues, DO NOTendturnatcheckpoint.

31globalin-progress bugs/ownership: CARPET named-cardliteral protection correctly
keepsfixednames, butRiteFlame _add_mana_per_each readeronlynamed~ nowPARTIAL→noRR.
Carpetapprovedconsumerliteralfix+auditothernamed~ incldecklimits/statics203,
notrevertingcorrectliteral semantics. SteelpausedrelatedRitefail communicated;
next31inventorymustproveZERO FULLloss. Flash new own_turn_history_known set
JSONnondeterministicorder causedglobalroundtripfailures; nowtypedliststr stable
initialization/dedup landed, freshxdistrerunsactive. Neverrelaxroundtriptests.
ROOT31fiveFINAL17own+86related=103uniquePASS, noactiveROOTsessions orsourceedits.
Counter31fivecomplete144PASS;Temur31fivecomplete61PASS. Theirnext32plans read-only.
Carpet31sevenactive inclRootpathactualArborCage no-retopproof; Flash31fivehistory
active;Pal31sixexchangesactive;Steel31next5read-onlyscoutingstillunreleased.


LATEST30FINALFIX STATUS: Palcollateral+viewlazyimport **45PASS**, bothunexpected
canonicalnowproved. FlashGodhunter fixedunion+goad **6PASS**, allsixclassFULL;
333combinedrun stillactive. SteelDynaheirinfofallback160PASS, specialcycling7PASS
(includingXoriginal/copied, actualabilitymana4, upstreamcostnegative); coldcallback
freshprocess final+relatedpendingtrueexit. Parentpostfixmypy50795 CLOSED0 4roots
casting/special_payment_tails/view/statics PASS; includesnative criticalfixes.
DO NOT30finalclaimuntilSteeltruecoldexit evidence; allother30requirementsdone.

ROOT31 FINAL/STABLE **17ownPASS** (10second13602, 4otherexpanded12824PASS except
onefixturegrowthwrongmanaRfixedand66240PASS; nativecold65338PASS; blink19467PASS).
Allroot31sessionsCLOSED. Related22146 CLOSED1 **75PASS+2obsolete-refusal failures**
Tellah/LordPain bothalreadyfullpositivepreviousbatches; removedexactMANUALrows.
Final13345 CLOSED0 **14PASS** (3remainingrefusals repeated+11LordPain positives),
so **86unique related /103root31scoped totalPASS**. Ruff/diffPASS. No newruntime
schema/callback. Pureparserleaf+scriptparse+definehooks (Yetiif attrtrigger plus
nativeeffectonly_if attreresolution required; bothnowproven actualUnsummon).
ROOTnext32notstarted. Temur31 **61PASS** complete5; Counter31 **144PASS** complete5.
Carpet31nowSEVEN addsapprovedRootpathPurifier parser-only Basic-land/library
supportforactualDryadArbor+Cage+Emberno-retopproof; alsoapprovedcopying.renamed
namedliteralprotection parallelself_text, and top-loop dest[c]=='top' guard.
Flash31ownturnhistory5schemaactive; Pal31exchanges6active; Steel31next5scouting.
Expected31currently33 withoutSteel, 38ifnext5released.


30 INVENTORY/TYPE/CORE COMPLETE BUT NOT FULLY VERIFIED YET:
**28,302 FULL / 3,766 PARTIAL provisional**, commanders3002. 39promotions=
37expected+AmassComponents+ErrandRiderGondor; ZERO FULLloss. Artifact
`/tmp/fyodor-thirtieth-diff.json`, inv6779 CLOSED0, type17504 CLOSED0
492modulesPASS after mana_ridersctxannotationonlyfix (initial27001 CLOSED1),
core98524 CLOSED0 91PASS, Ruff/diffPASS. DO NOT CLAIM30COMPLETE until:
- SteelDynaheir activationhaste: info lost when ability_problem(plan=plan,info=None).
  Approvedone-linecan_use_tap fallbackplan.info applied/targeted160PASS.
  NEW boundary: native cycling/transmute special_payment_tails→_stacked misses
  PaymentRecord/originalcostX. Steelapprovedscopedpaymentreceipt+originalXfacts
  inexistingcallback, actualXcycling/4+cycling/coldpositive needed. WORKING.
- FlashGodhunter mixedselector outercontroller ignored. Scopedfallback union
  toexisting 'key1|key2' fixesbranchbinding; canonical/goad6running. No coverage
  classchanges; lateactualpaymentnativeKraken LordAtlantis sacrificedwhilepay
  OppressiveRays confirmedPASS. Exactfixawaitfinalproof beforeclaim.
- Pal TWOcollateral:6nativecasesPASS; coldactualview BEFOREfirstaction exposes
  existing circular view→licids→payment_continuations→replace→scripts→licids.
  Approvedlazylicidsimport atviewusage (no registryreorder). Need8totalproofs.
No30inventoryrerunafterruntimefix:31sourcealreadyactive; next31inventorychecksall.
Record30classifications unchangedbyfixes; type/relevantnativechecks afterfixes.

31 ALLSEVEN SCOPES RELEASED:
Rootcreaturedamage5 draftnowapp/rules/creature_damage_followups.py +parse+define
hooks; canonical4initialFULL, Bindlowerfirstletterfix makes5. First9PASS/1real
Yetiinterveninggate failed: definition.if onlycheckedattrigger; addednative
only_if sourceonBF to effectsasnativeparsewould. Second10RUN13602
`/tmp/fyodor-creature-damage31-second.log`; initial40601 needsclose.
Root31tests/fixture creature_damage_followups.py/creature_damage_followup_cards.json.
NeedactualWisecrackattacking/Durkwoodtarget sourcegone/flyingresponse/cold.
Plan `/tmp/fyodor-creature-damage-followups31-plan.md`.
Counterfollowthrough5 appimplementedparserleaf+removed_allBakucostrecognition,
Carpetconditional-search6 appimplementing approvedself_text literalcardnamedprotection,
Temurlinkedplay5 appimplementing resolvedlook≠liveplayFDauthority,
Flashprior-own-turnhistory5 RELEASED afterGodhunterproof/tmpplan,
Palnext5scoutingaftercollateral; Steelnext5notselectedwhile30fixing.
Prior30completeowners:Counter166,Carpet142,Pal189,Temur159 scopedPASS.
Root30six25own+116related=141PASS. AllROOT30sessionsCLOSED.


30SOURCE CUT/AUDIT ACTIVE: inventory6779 `/tmp/fyodor-thirtieth-inventory.json`,
mypy27001 initialsoleerror mana_riders.py278 objectindex; Steelannotationfixrequested.
Core98524 running, RuffPASS. Expected37 saved `/tmp/fyodor-thirtieth-expected.json`.
Allowners30appFROZEN, testsfinishing. Counter166PASS; Carpet142PASS; Pal189PASS;
Temur15ownPASS+relatedrunning; Flashproofsexpanding;Steelcritical6PASS+expandedrunning.
Root25ownPASS +115relatedPASS +oldobsoletePrisonBarricaderefusal nowpositive56118PASS
(logkicked-riders30-old-refusal) =141scopedPASS. Allrootfocus/relatedsessionsCLOSED.
Next31ROOT read-only5 plan `/tmp/fyodor-creature-damage-followups31-plan.md`,
canonicalcards sibling, draftleaf `/tmp/fyodor-creature_damage_followups31.py`.
No31repoedits untilaudit30complete. Carpetnext6conditional-search planready.


30ROOT SIX FULL provisional: Joint Exploration/Zuko's Conviction/Reclaim the Wastes/
Tribute to Urborg/Chocobo Kick/Blood Tribute. New parser-only kicked_spell_riders.py,
scripts dispatch beforeadamant. Nativekicked_gate/may_rest/search/return/pump/damage;
Bloodnative lose_life.bind='kicked_loss' thennativegainref onlyifkicked.
Rootfirst5 **21PASS**26986 `/tmp/fyodor-kicked-riders30-final.log`; Blood4 **PASS**90364
`/tmp/fyodor-blood-tribute30-final.log` correctedfixtureactualVampireNighthawkcost.
Related31966 115PASS/1obsoletePrisonBarricaderefusal (alreadyactualpositive
kicked_entries provesnativeexception), exactassert/titlecommentupdated; sole56118
running `/tmp/fyodor-kicked-riders30-old-refusal.log`. Allotherroot30sessionsclosed.
Docrootresearch/kicked-spell-riders.md. No root runtimehooks/schema/callback.
Allowners30 freeze-ready except Steel fixingactivatedcopy andCounterlarge mana:
Counterapproved casting._pay nativeoversizednegativeplainpooldelta chunk<=1000
fixforactualOoze1006, coordinateSteelauxlifehooks. Othersholdingapp, testscontinue.
Central30 audit NOTSTARTED; intended37 (root6+counter5+steel5+pal5+carpet5+temur5+flash6).


29FINAL VERIFIED **28,263 FULL / 3,805 PARTIAL**, commanders2996/3502.
39promotions (38expected +SilverquillLecturer actual handBear demonstrate3tokens
PASS49639), ZERO FULL losses. Inventory1152 CLOSED0, diff /tmp/fyodor-twentyninth-diff.json.
Type68759 CLOSED1 three chosen-module/local shadow errors triggers.py, name-only
fixedbyPal; final42660 CLOSED0 **486modulesPASS**. Core74699 CLOSED0 **91PASS**.
Ruff/diffPASS. Root18ownPASS42056 plus strengthenedsourcegonecold93109PASS,
Lecturer1PASS49639; related21847 180PASS/1obsolete demonstrate refusal failed,
removedexactobsolete param then remaining2refusals34596PASS. Allroot29closed.
Agent29: counter187, steel171, pal185, carpet125, temur76, flash288 scopedPASS.
ALLSIX batch30 scopes RELEASED: optional-look5, scaledcounterupkeep5,
combatpredicates6, handlimit5, linkedFDexile5, activatedcopy5. Rootkickedriders5
parser-only leaf IMPLEMENTED, /tmp/fyodor-kicked-riders30-plan.md.


29SOURCE FROZEN: central inventory1152/mypy68759/core74699 started; RuffPASS.
Root expanded16PASS, cold17PASS, final18 includes multiDoctor test running42056;
related21847. Agent scopes all source frozen, final regression reports pending
flash only. Do not release30source before inventory completes.



28FINAL VERIFIED: **28,224 FULL / 3,844 PARTIAL**, commanders2,992/3,502.
Exactly41expectedpromotions, ZERO FULL losses. Inventory14539 CLOSED0
`/tmp/fyodor-twentyeighth-inventory.json`; diff/expected siblings. Type71128
initial3annotationerrors nonmana_combat_costs only, fixedsource, final83242
CLOSED0 **480 modules PASS** `/tmp/fyodor-twentyeighth-mypy.log`; core58629
CLOSED0 **91PASS** `/tmp/fyodor-twentyeighth-core.log`;Ruff/diffPASS.
ALL28sixnonmanacombatcards nowfullyverified **33own+131related=164PASS**,
including5freshprocesspaymentresumes, nativeAshaya+Progenitus+RIP616order,
commanderreplacement/tokenridercontinuation, DwarvenRuinsreservedtapRallowed/
selfsacRRforbidden, cancellation+exactsource/order/samesourcelegalTap→Sac,
SpreadingSeas legalchosenorder(nativeIslandbeforeaura)vsinvalidorderatomic,
AngelJubilation doesn'tban declarationfee sacrifices (notspell/abilitycost).
All28roottool sessions CLOSED; root8 176+139 scopeduniquePASS (overlapnotglobal).
NewMove.blind defaultFalse andnativeCounterCost trustedcomputedX1005→201 covered.

29 ALL SEVEN SCOPES RELEASED/ACTIVE, NO CENTRAL29FREEZE YET:
- Rootnonhand5 `/tmp/fyodor-nonhand-casts29-plan.md` +cards.json. APPIMPLEMENTED
  FULL5provisional; first13actualcanonicalcases RUNNING5246
  `/tmp/fyodor-nonhand-casts29-initial.log`. Newleafnonhand_copy_riders.py;
  values._sized not_hand castquantity +history._cast_counts exactfromNone-safe;
  cast_limits cascadegrantkeyword whitelist+mappingdemonstrate;
  casting._demonstrate_trigger countsintrinsic+grantednativeinstances using
  originalrecord.cast_from intwocastpaths; copying optionalbind→job.did sets
  nativepaymentref falseinitial/trueonactualmake_copy (DisplayofPowercan'tcopy
  mustnotconsumeSpideronce); nativecopy_gain(permanentonly)+paidgate skip3.
  Initialtests fixtures/nonhand_cast_cards.json, test_rules_nonhand_casts.py.
  NeedproofsDisplaynotcopy/once, optionaldecline/paidMizzixcold, DoctorGRY/exile/
  commandfirst/multipleDoctors/intrinsicretention, exactStackLKIcopies, response
  historychanges/copiedFluxdrawamount. No nativepaymentrewrite.
- counterrecipientderivedSIX **187PASS**, APPSTABLE, docs group-counter-values.
  SovereignOkinec/Phyresis/Vraska/AkuDjinn/ParallaxInhibitor/ZarOjanen. Shared
  effects.add_counters recipient_stat freeze +leaf; no schema/castingchanges.
  StaleNehebrawmanaassertion2upgradedmana_pool, exactfocusedrerunsPASS.
- steel Adamant4+PrimevalSpawn FIVE **171PASS**, APPSTABLE. Native prospective
  copy/Humility/self-entry exilediversion, copiedcostdecision vsactualmana,
  actualSwords LTBSpawnexiles10/budget(no sandboxmanualmove fakeLTB). Docs
  adamant-entry-payment-family; logsadamant-entry-final +primeval-ltb-verified.
- pal keyedplayerFIVE SewerNemesis/Sawhorn/TriarchStalker/BeckoningWisp/CursedRack
  `/tmp/keyed-player-next-plan.md`. AllFULLprovisional/initial14actualpass,
  expanded21running. Newno_max_hand timestampstream fixes officiallaterSET
  overridingearliernoMAX; oldlist-only ambiguous orderexplicitcleanupnote with
  safe firstnativebeginbound. Transientengine.beginhand_size NameError FIXED,
  affectedotheragentsfreshprocessreruns nowpass; don'tworkaroundstaleprocess.
- carpet split-search FIVE `/tmp/split-search-family-plan.md`; 125finalrunning
  afterprior123PASS. NissaPilgrimage/Viewpoint/Boreas/Verdant/Druid. NativeAgent
  actualexile+nativepermissions BEFORE Druidroll fixedleafhookorder viafactor
  _exile_search_finds, exactpacketremove avoidsdoublemove. Verdantcopiedaltcost
  localPaymentRecord.alternative (notcast_fromNone predicate), DO NOT weaken
  globalconditions._cast_holds (actualpermissionentryconsequentsoriginalonly).
  Sourcesstableheld; next30read-onlyPlanarAtlas/FertileThicket/CreamCrop/QuestUla/
  NissaSteward scouting, no30appreleaseyet.
- temur linked-owner FIVE **76PASS**, APPSTABLE, docs linked-owner-returns.
  ParallaxWave/Tide/Nexus/Gravegouger/AngelSerenity. Native_discard_next optional
  link=False newfullpaths/default/cold propagation recordsactualexactexile,
  preservingnormaldiscard. ActualNexussourcegone/controlswap/coldhandchoice;
  Angelmixed3/ownGY/sourcepretargetSBA/Cloneentry cold allproven.
- flash blocker-evasion SEVEN releasedafter28done: AetherWeb/AetherflameWall/
  WallDiffusion/HeartwoodDryad/StreetSavvy/StaffAges/DragonHunter; narrow native
  statics+combat.block_problem ordinaryORasthough modes, no realkeywordmutation;
  printedabilitylostHumility vs externalAura/Staffdirectrulespersist distinction.
  First19shadow/flyingclassificationcases running. No costengineedits29.

Root29 imports/dependencies alreadybeforehooks, RuffscopedPASS. No29inventoryyet.
All user workauthorized; continue all remaining PARTIAL cards, usesixagents,
no commits/push/deploy, no finalcheckpoint response. Original collection/private
importeddeckoffline work preserved andcovered91core. Next immediately inspect
5246initialnativefailures/tests, expandcold/Displaycopy/Doctor cases; awaitagent
29freeze +remainingtests thencentralinventory/type/core andRELEASE30withoutstop.

Historicalchronology below; checkpoint above wins.


27 FINAL VERIFIED: **28,183 FULL / 3,885 PARTIAL**, commanders2,988/3,502.
45 promotions=44expected+PermafrostTrap, ZERO FULL losses. Inventory36599
CLOSED0 `/tmp/fyodor-twentyseventh-inventory.json`; exactdiff sibling-diff.json
and44expectedlist sibling-expected.json. Type72189 initial472PASS; after all
Crypsis+Permafrost semantic fixes finaltype94745 CLOSED0 **475 modules PASS**
`/tmp/fyodor-twentyseventh-final-mypy.log`. Core89471 CLOSED0 **91PASS**,
finalRuff/diffPASS. Initial inventory39483 deliberatelyterminated143, don'tuse.
Permafrostactual6+nativehistory76+priorTrap19=101PASS; new optional Entry.colors
snapshot at native entry freezes actual as-entered colors, no fabricated current
color fallback for legacyNone. NativegreenElf recolor/departure/controlchange
andnongreen→green allproven, tap/skipuntap U-cost actual. Crypsisofficialcurrent
recipientcontroller fixed; ephemeral Characteristics.targeting_controller now
separates targetingchooser from actualcreature sourcecontroller. Realstolen
Bowmasterssole-target fizzles withNOArmy+freshcold, all254uniquequalitytestsPASS.

Root27 **25 own+141related=166 uniquePASS**; counter5 **146PASS**; carpetsearch5
**126PASS** +conditional-look5 **190PASS/1expectedoldemptyparamskip**; temurhistory6
**101PASS** +namesearch5 **50PASS**; steelspent5 **283PASS**; flashgroup4 **36own**
with190finalpreparedattackregressionsPASS+earlier268preframe. PaidAttackers native
frame locks legality/cost beforemanaactivation, exactOIDs filterdeparted/reentered
objects, actualPhyrexianAltar support sacrificed after group legality sync+cold.
All27actualscope sources stable/verified; no commits/push/deploy.

28 CENTRAL AUDIT NOW RUNNING (SOURCEHELD): inventory14539 -j2
`/tmp/fyodor-twentyeighth-inventory.json`, type71128 `/tmp/fyodor-twentyeighth-mypy.log`,
core58629 `/tmp/fyodor-twentyeighth-core.log`91expected;RuffPASS. Flashholdconfirmed
importedcostsourcesstable; sixprovisionaltestproofs23stillrunning afterscaffold
settleimport/Plainsmissing corrections. ALL other35canonicalproofscomplete. If
actualflashbugappears reportBEFOREedits, terminateinventoryifsemanticcodechange
needed. Do notfake41verifieduntilactualfinalsixproofsclear.

28 ROOT FINAL ALL8 STABLE: conditionalpermissions5 **26own+150related=176PASS**,
entrythresholds3 **21own+118related=139PASS**, logs conditional-permission28-final/
related andentry-threshold28-final/related. ALLROOTTOOLSESSIONS CLOSED, including
77782 (heavycopy34 finished150total0),91888(118total0),92273(21total0),69689collect0.
ScopedRuffapp+diffPASS. Root29read-only plan `/tmp/fyodor-nonhand-casts29-plan.md`
+cards.json reservesSurgeBrilliance/ImpendingFlux/TwelfthDoctor/SpiderVerse/Mizzix,
all5canonicalPARTIALreconfirmed. Nativecountcast_from/not_hand+first-from ledger,
demonstrate/copy_gain/delayedsac frameworks exist. No29appchanges.

28 central audit NOTSTARTED yet, waitingflashproductionholdafterSeasorderproof.
41 expected `/tmp/fyodor-twentyeighth-expected.json`:35fullyverified othercards,
6provisionalnonmanaattack/blockcost cards. Allotheragents importedsourceheld.
Expected35=Root8+counter5+steel6+pal5+carpet5+temur6. All sourceknownstableexcept
flash23proofrunning, typedcost_moves/intentreservation/selectedorder/CandCPS
frameworknative. Do notmarkFULL if rejectslegalcostorder instead of permitting
valid alternateorder. SupportsselectedDwarvenRuins tapRbutreservedsacRRdenied.

29read-onlyplans READY (NO29APPRELEASEYET):
- counter recipient-derived6 `/tmp/group-counter-derived-plan.txt` +next-counter-candidates
  SovereignOkinec/Phyresis/Vraska/AkuDjinn/ParallaxInhibitor/ZarOjanen.
- steel Adamant4+PrimevalSpawn `/tmp/fyodor-adamant-entry-payment-five-plan.md`;
  paid/copydivisionSundering; Cauldron optionalreturn notoptionalmill;
  Primeval prospectivecopy/Humility nativeentrydiversionmustproven.
- carpet split-search5 NissaPilgrimage/ViewpointSynchronization/BoreasCharger/
  VerdantMastery/DruidEmeraldGrove; exactfoundsubsetBF/resthand/shuffle native.
- temur linked-return5 ParallaxWave/Tide/Nexus/Gravegouger/AngelSerenity;
  missingnativeownerreturngrammar+Angelclosedheterogeneoustargetunion.
- pal nextread-onlyqualifier/choicefamily scouting.

28 ROOT EXTRA THREE APPSTABLE: ApocalypseHydra/DustAnimus/Grimdancer actual21
PASS `/tmp/fyodor-entry-threshold28-final.log`92273 (pollclose). First18 testlog
73872 hadONLY stale loadedexpected3copytokens (actual2correctper111.12), corrected
assert2 andfresh21allPASS; noenginebug. Newentry_value_counters descriptors X
threshold +paired conditionalcounters; replacements._counter_amount entry_condition
ctx excludesincoming underAshaya; explicitunknownmanualX note; counter_choice
native3pair singlechoice expands2keywordcounters. ColdGrimdancer/substantive
DoublingSeasonXspellcopy/Solemnity/Ashaya3Forests+Ashaya=4beforeDust allPASS.
Related91888 running entry_values23+kicked20+wave7c, logentry-threshold28-related.
Rootconditional5related77782 stillrunning CPU~82%, 130+green7min (card_copy_casting
heavy saved/replay). All otherroot sessionsclosedapartfrom77782/91888 and
92273/73872/26279 needpollclose. No productionpendingroot8.

28other scopes STABLE: counter5 **154PASS**; steel6 **174PASS**; pal5 **333PASS**;
carpet5 **83PASS**; temur6 **127PASS**. Flash6opt-in declaration-cost foundation
integrated/testsactive; noFULLclaims untilfullatomic/replacement/order/realcases.
Native Move.blind defaultFalse added for FD hand-exile no ownerlook (Gonti default
unchanged). Sage trustedcomputedX separated from input intent, 1005→201actual.
Next29 plans read-only counter6 `/tmp/group-counter-derived-plan.txt`, steel
adamant4+PrimevalSpawn investigation. No29appreleasedyet.

28ROOT FIVE APPSTABLE:26canonical PASS `/tmp/fyodor-conditional-permission28-final.log`
96876 completed (pollclose); related77782 running `/tmp/fyodor-conditional-permission28-related.log`
modules cast_entry_permissions25 +wave19c_ifyoudo +wave24b_review +cyclinggraveyard
+card_copy_casting_family. ScopedRuff/diffPASS. No root productionpending.
Cold Demilich four-of-five nativecost choice actualfreshprocess+replayPASS;
UndeadrealBolt nonZombie/Zombie/none, DoubleMajorcopynoentrycounter; Qasali
realp2attackp1vsother andsingleTempleGarden, no mana freeflash; Sproutbacknative
Salve gain3 thenownendsteppaid4GG, decliningnolaterpermission, nativeCrypt exiled
originalsource beforetriggerresolution; Lightwheel speeds0/3/4/5 +dropto0aftercast.

28 RELEASED/NOW ACTIVE:
- Root conditional casting5 UndeadSprinter/Demilich/SproutbackTrudge/QasaliAmbusher/
  LightwheelEnhancements. New conditional_cast_permissions.py nativeleaf +hooks
  scripts._define/permissions.define_static, nativefree_pool exactself_gy, hand
  livewhile/flash. Initialcanonical5FULL+Lightwheel4actualPASS; Demilich3fixture
  missingPonder correctedcanonicalfixture, fresh12test session4109 running.
  `/tmp/fyodor-conditional-permission28-{cards.json,plan.md}`; test module
  tests/test_rules_conditional_cast_permissions.py, fixtureconditional_permission_cards.
- Counter arithmetic5 Sarulf/LightningCoils/LilyBowen/SageHours/NuclearFallout,
  `/tmp/counter-arithmetic-family-plan.txt`; native actualremove bindings/capturedX,
  floor0extra_turns mustskipnative0→1 default. No paymentrewrite.
- Steel spent-mana SIX Tellah/Chandra/Wurmquake/Magmablood/Transcendent/Exert,
  `/tmp/fyodor-spent-mana-effects-six-plan.md`; actualcontrollerdrawn onlyforNotion
  Thief, originaltokenrecipeWurmquake, exacteventmanatotal. Firstnativecasesactive.
- Palantir common-color5 TsaboAssassin/BarrinUnmaking/HeroicDefiance/JadedResponse/
  CallToArms `/tmp/common-color-next-plan.md`; strict/tiehistogram officialsemantics,
  Callpairedplayer/color/native603.8state triggers, nofakeparseronly.
- Carpet land-or-cast5 OmenMachine/WildEvocation/UnexpectedResults/AudaciousSwap/
  RonaHeraldObliterator, nativeas_player/free_cast required/entry CPS, ownernot
  controllerSwap, optionallanddeclinedUnexpected mustnotreturnself.
- Flash nonmana declarationcost SIX Leviathan/ExaltedDragon/FloodtideSerpent/
  FloodedWoodlands/Reclamation/HollowWarrior `/tmp/fyodor-nonmana-declaration28-plan.md`.
  RootapprovedOPT-IN prepared cost_moves nativeexactref/Cand/commander/riderCPS
  foundation; no globaloldcostpaymentchange, noFULLuntilactualatomic/replacement/
  tap→sacreuse/coldproof. All6agentsbusy so ownsfoundationitself.
- Temur finalPermafrost101done, next28familyread-onlyscouting; avoids carpetabove.

Below is historical development/audit chronology; newer checkpoint above wins.

Central27 FINAL audit running: inventory36599, mypy72189 (after combat local
rename), core89471 original stillgreen, RuffPASS. All sourceheld. Expected44
names `/tmp/fyodor-twentyseventh-expected.json`. Palantiridentified further
native targets.can_target conflates actual sourcecontroller with chooser;
prepare read-only exactcase, fix AFTER inventoryends BEFORE finalCrypsisFULLclaim.
Preserve catalog counts if parsercoverageunchanged; fresh type/target tests.

Historical interrupted audit: Central27 audit started with44 expected FULL promotions. Initial inventory39483
was deliberately terminated CLOSED143 before Palantir official Crypsis ruling
correction (dynamic opponents follow protected creature's current controller).
Do not trust partial inventory file. Mypy98396/core89471 can finish; inspect
and rerun final type if source changed. Ruff passed. All other imported sources
held; root25own+141related=166 distinct PASS, latestown93087 CLOSED0.
Root next read-only plan `/tmp/fyodor-conditional-permissions28-plan.md` five
Undead Sprinter/Demilich/SproutbackTrudge/QasaliAmbusher/LightwheelEnhancements;
canonical fixture sibling28-cards.json. NO28root app edits until auditrelease.

Batch27 implementation progress: root cast-permission riders five canonical
FULL with initial22 gameplay cases passing; expanded23+native related suites
running `/tmp/fyodor-cast-permission27-related.log` session6378. Root working
mypy80614; no central source freeze yet. Counter5 verified146 tests; carpet
search5 verified126; temur history5 verified19 focus+380 related (obsolete
Jetmir refusal removed, provenance17+selected9 pass); flash declarations4
32 own, combined268 progressing; palantir quality5 and steel spent-mana5 active.
Producer-only3 deferred honestly: filter planner lacks exact serialized input
allocation necessary to preserve restricted final-payment mana. No unsafe
producer filtering or solver rewrite landed.
Next released overlapping work: carpet conditional looked5, temur name_search5;
counter next family scouting. Root must central audit current final stable
sources when all active source scopes agree to freeze; expected promotions
must include these next families if landed before inventory.


26FINAL: 28,138 FULL / 3,930 PARTIAL; commanders2,987/3,502. All39expected
promoted, ZERO FULL losses. Inventory23073/type29115/core28132 CLOSED0;
466 modules/91 shared checks/Ruff/diff PASS. Palantir115 final PASS.
27 all seven scopes released and active; root cast-permission riders5.

Historical26 audit notes (completed): all39expectedcards nowimplemented/canonical
gameplayproven, no importedapp editsuntilrootrelease. Inventory23073
`/tmp/fyodor-twentysixth-inventory.json` +stem.log -j2 RUNNING; mypy29115
CLOSED0 `/tmp/fyodor-twentysixth-mypy.log` all466PASS; core28132 RUNNING
`/tmp/fyodor-twentysixth-core.log`91expected; Ruffexit0 +diffPASS. POLLtrueexits.
Palantirfinalselectedsuite115stillgreenrunning sourceheld. Other26allfrozen.
PalantirGLOBAL facefixnowdone: actualstack selected BASEprojection viaStackEntry.name
inlayers.prepared +exactstackLKI helperstack_faces;Xexcludedpreserves existingcontracts;
missingface.colors inferredfacecost/indicator, explicitempty/devoid/CDApreserved.
7actualSpellSnareWear/NegateStomp/copiedWearLKIcolor/fused/paidX testsPASS.
RootVesuvaREALcachedcopyregressionfixed: copying.entering cachehitreappliesd.tapped
withoutrebuildingrecipe/sourceconditions. Before skippedVesuva forcedtappedafter
additionaltype/life/orderchoice;44chosenlandlife+conditionalcopyPASS47836CLOSED0
`/tmp/fyodor-vesuva-cached-entry.log`, bothlife pay/decline assertforcedtapped.
Steel37canonical+118related155PASS;finalcoldprivateface-down-IDtestusesactualnewstack
cardID afterconcealment (oldIDinvalid), noappworkaround. Docsmixedpurposemanafinaldone.

27read-onlyplans READY, no27appreleaseyet: rootcast-entry-permissions5;
counter `/tmp/counter-removal-result-family-plan.txt` +fixturefive AetherSnap/GiveTake/
HexParasite/MutatedCultist/PriceBetrayal; carpet `/tmp/search-packet-family-plan.md`
five BurningRune/ThreatsUndetected/EcologicalAppreciation/EmergentUltimatum/SignalClans,
reuseexistingrefused_zones Gifts/Intuitionpipeline notnewengine; temur
`/tmp/fyodor-history-traps-plan.md` Whiplash/BalothCage/Lavaball/Runeflare/Needlebite
nativeper-playerledgers,PermafrostdeferredbecauseEntrylackscolorssnapshot; flash
`/tmp/fyodor-declaration-groups27-plan.md` honestFOUR Okk/OrcishConscripts/ScarredPuma/
EkunduCyclops needslegalCOMPLETEdeclarationgroups+requirementsDPoptionalcompanions,
notparser-onlyFULL. Rootaccepted4pendingauditrelease. Steel
`/tmp/fyodor-producer-only-mana-plan.md` nativeproducerconstraints3 MyrSuperion/
Imperiosaur/SecurityRhox; filterINPUTmana maycomeotherproducer whileonlyfinaloutput
paymentrestricted, noallocationrewritepromiseduntilnativeplannerchecked.
Root27copieruleproof `/tmp/permission-entry-copy-rules.md`: NONEofWorldheart/
HundredBattlepermissionconsequentriderscopied,400.7h requiresactualoriginalcast;
707.10 alternativecostdecisionaloneinsufficient (twoindependentagentsagree).

25FINAL VERIFIED:28,099FULL/3,969PARTIAL commanders2,983/3,502. Exactly37
promos=36expected+CosiTrickster validated7canonicalcases/cold/replay, noFULLloss.
Inventory12504/type45925404/core9147607 ALLCLOSED0;Ruff/diffPASS.
Cosi7 `/tmp/cosi-shuffle-verified.log`, actualopponents nativeFeldonCane optional
yes/no, ownexcluded/multipleopponents/currentcontroller/sourcekilled. Noappfix.
ALLROOTSESSIONS CLOSED. All26scopes RELEASED/NOWACTIVE:
rootentryvalues5;palantirsourcequalities6;counteruntargetedcounterdistribution5;
carpetopponentchooseslooked6;flashcombatcost6;temurattackingTraps5;
steelmixedpurposemana6. Preservehugeexistingtree, no commits/push/deploy.

26LATEST ROOT5 STABLE: actualcanonical23 +kicked20+conditionalcopy21+history42
=106PASS `/tmp/fyodor-entry-value-regressions.log`26122CLOSED0. Rootfive now
Murktide/Sheriff/ThoughtSponge/Slumbering/Canker nativeentryvalues. NewCostContribution
card_types optional snapshot pre-delvecost casting1523 only; exactpaidI/S preserved
throughDoubleMajor/leaveexile (607.2q/608.2h). Missinglegacysnapshotexplicitmanualnote.
Thoughtofficialcountsdepartedopponents,maxnotsum; SheriffLivingDeathsamebatchnotcount;
Cankeractualsavedopponent→controller player:<id>selector; SlumberX0..5/tappedthreshold
anduncastX0. Fixednullablecopied/nonXStackInfo.x int(None)→0 inentry_x, agentruns
loadedoldlinefailedbeforefreshretries; CURRENTfixed. RootRuff/diffPASS;docsentry-value-counters.md.
Oldshieldnegativeparamtest_rules_copy removedonlyobsoleteUndercovercase; remaining
manualwordingsPASS root83417CLOSED0;carpet187relatedotherwisePASS+25own.

26DIAGNOSTIC465modules87515CLOSED1 hadonly2effects.pyaliascollisionerrors;
counternew_counter_distribution importalias renamed_unique, oldcounter_move_distribution
registrykept. Both handlersRESUME+PRIMITIVES freshimportverified; RuffPASS.
26currentfrozen: root5=106;counter5=25own+151related176 inclREAL704.7SBAfix
preannihilationdyingLKIrestore (HydraBlackSun,Proteanremovedtriggers,Modularproof);
flash6=25own+58related83, temurTraps5=29own+130related159,carpet6=25+187.
Palantir6:sourcequality17+expanded/coldgreen butactualWear exposedGLOBAL stackbase
facebug. Approvedboundedlayers.prepared actualStackEntry.nameBASEprojection+exact
stackLKIsameprojection;Xstaysoutsidebase toavoidexistingdoublecount. Needsactual
SpellSnareWear/NegateStomp/fusedproof,sourcequalityowncold. Steelmixed6baseline27green,
extended37running; fixeduniformGGcolorselect3handlers; Cultivatorpermanent-only
vsCyclinghand, RoomhintPurposekindunlock vsability, coldhidden-IDtestcorrected.
DO NOT CENTRALAUDIT26untilpalantirglobalfacefix/steelfinal37signalstable.

Root27read-onlynext5plan `/tmp/fyodor-cast-entry-permission-family-plan.md` +fixture:
Intrepid/HundredBattle/Worldheart/Osteomancer/RisenExecutioner. Nativepermissions+
finality/entrycounterriders+Forage/dynamicgeneric. Copies getNONE ofpermission
consequentcounterriders (400.7h/707.10 distinction, carpet+steelindependentinterpretation,
noofficialspecificcopyruling). Nativekicker/evokechosen-costchecksseparate.

25CENTRAL SOURCE FREEZE/AUDIT RUNNING NOW: all36 expectedcards implemented with
gameplayproof. Sessions: inventory12504 `/tmp/fyodor-twentyfifth-inventory.json`
andstem.log -j2; mypy25404 `/tmp/fyodor-twentyfifth-mypy.log`; core47607
`/tmp/fyodor-twentyfifth-core.log` same91 as24; Ruffexit0
`/tmp/fyodor-twentyfifth-ruff.log`. POLL trueexits, compare FULLpromos/losses vs24.
No importedapp edits until rootreleases afteraudit. Expected36 scopes:
rootkicked4; countergroupchoices6; palantirderivedcolor6; steelentrypayment5;
flashcreaturecombatcost5 (+steelreal manaabilitytax integration); carpetlibrary5;
temurbehold-exileChampions5. Allsources stable; agentsrelatedtests/read-only26.

25AUDIT UPDATE: inventory12504 CLOSED0 shows37promos (36expected +Cosi's
Trickster collateral fromnative libraryshuffleevent), zeroFULLlosses:28,099FULL/
3,969PARTIAL commanders2,983/3,502. Carpetassignedcanonicalactualshuffleproof
forCosi beforedeclaringcheckpoint. Mypy459PASS25404CLOSED0;Ruff/diffPASS.
Core47607 STILLRUNNING91expected; POLL actualexit. No26releaseyet.

25FINALscopeproofs: root20own+104related124PASS acrossruns (newactualDoubleMajor
copiesDr@kicker/discard-object2counters/flying `/tmp/fyodor-kicked-entry-copy.log`
48354CLOSED0). Counter19+90=109PASS; palantir24+143=167PASS plus2typeguard;
steelentry35+143=178PASS; flash28+steel6mana-native +combinedElf/Gloom30PASS,
relatedrunning; carpet22+75=97PASS; temur32+254=286PASS.
Diagnosticmypy67410CLOSED1 had8errors3files: counter Rowdictannotation->Mapping;
palantir layers optionalinfo guard +2focusedPASS; temurcosts localvariableshadow
renamed. Allfixedbeforecentralrun. Diagnostic459modules andRuffPASS.
Rootlegacy missingdiscardedMVsnapshot now explicitlynotesmanual counters rather
than silentlypretendingknown0. Newrecords alwayscapture exactdiscardedobjectMV.

Root26read-onlyplan `/tmp/fyodor-entry-value-family-plan.md` +canonicalfixture:
MurktideRegent/SheriffSafePassage/ThoughtSponge/SlumberingTrudge/CankerAbomination.
Counter26plan `/tmp/counter-distribution-family-plan.txt`: Vastwood/FeastVictorious/
InvokeJustice/Stumpsquall/BlessingFrost. Rootrulesreview107.1c+608.2d confirms
zerochosenrecipientsallowedforanynumber; nonemptyfixedtotalfullyallocated; each>=1;
impossiblecounterrecipientsbarred (protectionirrelevantuntargeted), nativechanges.
Palantir26plan `/tmp/derived-source-protection-plan.md`: Rebbec/Haktos/Lavabrink/
MirrorGolem/RunedHalo/Tam. MVqualitiesneedannouncedX includingprospectivepaidcopy
preflight; planimmutable source_of-only MVadjustment avoidsnewCharacteristicsschema.
Carpet26plan `/tmp/opponent-looked-choice-plan.md`: Murmurs/AnimalMagnetism/
ThranTome/KarnScion/PhyrexianGrimoire/GuidedPassage, owner/viewer/chooser split.
Flash/temur26read-onlyprepactive;steelrelatedmana/paymentsactive. NO26appreleaseyet.

24 verified: 28,062 FULL / 4,006 PARTIAL, commanders 2,979/3,502. Exactly18
expected promotions, zero FULL losses versus23. Inventory29631 CLOSED0
`/tmp/fyodor-twentyfourth-inventory.json`; mypy453 PASS40188 CLOSED0;
core91 PASS38470 CLOSED0 (7 priorcoremodules85 plus recovery6), Ruff/diffPASS.
All root24 sessions CLOSED. Carpet then corrected genuine related Quistis/
Tinybones resolving Grant missing pending free-cast spend permission; original
unchanged regressions and three affectedmodules66 PASS. Temur related122 nowpass
with that correction. Need finaltypes after correction, cancombine25audit.

24own/related: rootThunderousVelocipede+StormEntity16focus+38history+56other
acrossruns; counterFleshDuplicate/UndercoverOperative/MaelstromDjinn148unique;
palantirplayerprotection4=135; steelactivationpayment3=134; flashHinder/Power267;
carpetJade/Hall32focus+related203initialpassed+corrected66; temurInvoke/Rod
30focus+122related152. All corrected expected18cards were catalogpromotions.

25 RELEASED all6+root: palantir derived-color protection6; steel entry-payment5;
flash creature attack/block costs5; counter per-object/kind counterchoices6;
temur Champions behold-exile costs5; carpet private opponent-library look5.
Root kicked-entry4 RavagingRiftwurm/Voidpouncer/PrisonBarricade/DralnuPet hooks
implemented, canonicaltests running64788 `/tmp/fyodor-kicked-entry-first.log`.
Root new kicked_entries leaf, exactdiscardedmana snapshotPaymentRecord field /
cost_payment DISCARD branch only; entrygrant condition independent of amount
so zero-MVdiscardstillflying; quotedselfdefenderpermission +currentabilityread.
Need check additionalchildcounter if_kicked gating, copycostrecord inheritance,
removed/changed discardedobject, nativeentrycounterordering and abilityloss.

25ROOT NOW STABLE: all4canonical FULL;19own+104related=123uniquePASS.
`/tmp/fyodor-kicked-entry-regressions.log`122PASS +soleoldgranted.py rawmana
assertion fixed to mana_pool preservingR1, correctedmodule3PASS96582CLOSED0
`/tmp/fyodor-kicked-entry-grants-corrected.log`. Nested discardedImage actual
opponentReanimate cast legally viaVedalkenOrrery (initialtestwrongtimingfixed),
copies AirElementalMV5 whileDralnugetsoriginal2 afteractualJSONreload.
RootRuff/diffPASS; allroottool sessionsCLOSED. Doc kicked-entry-compounds.md.
Currentownsource stable: root4, counter6, palantir6, steel5. Flash5/carpet5/
temur5 stillworking. Do not audit untilallappstable.

Completed23/24 newresearch eightfiles moved backend/docs/research→rootdocs.
Carpet jade-orb-study-hall.md stillbackend untilagentdone. No commits/push.

Latest verified catalog: 28,044 FULL / 4,024 PARTIAL, commanders 2,978/3,502.
Checkpoint23 promoted exactly 18 cards with zero FULL losses. Inventory
`/tmp/fyodor-twentythird-inventory.json`, mypy 448 modules, core 89 tests,
Ruff and diff checks all passed; root sessions closed.

Batch24 active: counter Flesh Duplicate/Undercover Operative; carpet Jade Orb/
Study Hall; temur Invoke Calamity/Rod of Absorption; flash Hinder/Power of
Persuasion; palantir Eon Frolicker/Absolute Virtue/Cliffside Rescuer/Figure of
Fable (135 tests passed, stable); steel Forsworn Paladin/Jetmir's Fixer/Paragon
of Modernity (134 tests passed, stable). Root Thunderous Velocipede and Storm
Entity stable: 15 focus + 38 cast-history tests pass (`/tmp/fyodor-entry-amounts-history.log`,
session20010 CLOSED0); earlier Velocipede+reanimation+replacement suite67 PASS
session54849 CLOSED0. Fixes genuine Solemnity zero-entry counter replacement
gap. Root Ruff/diff pass, all root sessions closed. Do not audit while active
sources change. Next read-only prepared: palantir derived-color protection6
`/tmp/derived-color-protection-plan.md`; steel entry-payment5
`/tmp/fyodor-entry-payment-family-plan.md`. No nextbatch app edits released yet.

23LATEST root VigorMortis/AberrantReturn IMPLEMENTED/STABLE: scriptsexactriders
annotate native return_card counter_condition (native actualmana-spent predicate,
objects=True) or-1/-1entrycounter. effects._return_cards evaluates paid-colorcondition
before nativeentry pipeline. No callbacks/solver edits. Canonicalfixture/test
`reanimation_entry_cards.json`/`test_rules_reanimation_entry.py`;14focus+71related
=85PASS exit0 session75413CLOSED0 `/tmp/fyodor-reanimation-entry-expanded.log`.
Tests actualG-vs-asthoughU, freecastwithfloatingunspentG, Doubling/Solemnity,
JSON-reloadedPhantasmalImageentrychoice, crossowner1/2/3target reanimation underYou,
0TElfSBA, duplicate/zero targets, partialfizzle. Initial11focus14267CLOSED0.
No rootGraveBetrayal/MasterBiomancer implementation yet (read-onlycandidatefiles).

23FOLLOWUP verified rootactualReverberate retarget copiedVigor doesNOTinheritG
spentoriginal (copygets0counter/originalgets1):1PASS74219CLOSED0. Roottotal15focus+
71related86PASS acrossruns, research reanimation-entry-riders.md. No rootactivechecks.

23currentallnonSoulscopes complete/frozen: counter4=25own+198related223PASS;
carpetmana3=37own+229related266PASS inclManaLeak/genericRites elective-source
affordance+emptyhand0-reveal/failedPay/declineescape; flashmass2=19own+152related
171PASS inclall3cold andREST/WS/historyprivateorder mergedcmd/unearthatomic;
temurpermissions3=23own+160related183PASS inclnewprivateborrow_identity stable
fullpathhash andpositivelegacyfallback; palantirplayerprot2=27own+88related115PASS
incl3cold, copieduncontrolledsourceowner vsstackcontroller, Noble/stolencommander,
attachmentSBA, QuestingBeastunpreventablecombat. AllownedRuff/diffPASS.

To speed remainingSoul/Drain bottleneck rootSPLIT task: counter_damage NOW owns
capped_damage_life.py +scriptsparseleaf/bindingrename +optin effects._deal capture
ofactualrecipientprelife/PW afterreplacementplan; creatureTcurrentatgain +native
lifegain andoptional sourcePaymentRecord.x_black_spent cap(Nonelegacy=>0). Both
canonicalparseFULL andinitial15damagecapcases mostlygreen, finaltestsactive.
SteelONLY owns actualB-on-X solver/CPS/PaymentRecord schema andallocationtests;
carpet independentpeerreview proved true helperassignment bug (convoke fixedB vsX
changesfeasiblek). FIX implemented scalarBEFOREhelpercommit, P.assign per k,
registered continuation only _pay_spell (NO originalcast/already-paidcostsrerun).
CanonicalWandactualconvoke regression drafted. Exactslots mustexclude synthetic
convoke sources fromactualBLACK. M.Payment/Record x_black_spent Nonelegacy/0copies,
newSoulchosen scalar. Root approved noexplicitXdue UI: onlyobservablek choice.
No pending sourcechanges outsideSoul/cap pair, unlessnewtests exposebug.

Soul LEGACY correction: PaymentRecord.x_black_spent=None is UNKNOWN, notzero;
root/steel/counteragreed doNOTsilentlyundergain. Counteradding boundedmanual
legacy-restoration choice+typed/eager/coldresume, onlyoldmissingprovenance;
knowncaps/actualdamage andannouncedX upper bound constrainit. Newcasts/copies/
free0 remain fullyautomatic. Earlier None=>0 instruction SUPERSEDED.

Interimtype80761 CLOSED1 447files:zones positionlocal +counterleafrefshadow +roles
rules.replace shadow allfixedbyowners. Secondtype26412 CLOSED1 448files sole
roles dc_replace missingimport, palantiraddedactualimport (confirmed) andRuffPASS.
BothinterimRufflogs oldsoleownerissues nowfixed. Need FINALtypes/Ruff onceSoul
sourcesstable; no23catalog/core startedyet. Allroot sessionscurrentlyCLOSED.

23 agents current: counter4 nowFULL,22ownPASS expanded223runactive sourcefrozen;
carpetmana3FULL25focusPASS finalextras/relatedactive; flashmass2FULL12focusPASS
inclmergedcommander+unearthtrueatomicbatch, expandedprivacy/coldactive; temur
duration3 parser/runtimeimplemented but confirmed borrowed-linkscope collision
in existing abilities_of.link_scope (normalizes every hiddenlenderOID .0 tosame
object.0); stableidentitydesign investigation/fix authorized preserving private
renumbered abilityhints. Palantirplayerprotection importsfunctional aftertransient
layers chars alias NameError blockedothers (fixed); Noble/TNN testsactive.
Steel confirmed/fixed X1000 stackoverflow fromhybridexpansion via native >=256slot
iterativeDFS fallback preservingnormal algorithm/branchorder/MAX_SEARCH; actualRats
X1000+6solverparity7PASS. Soul/Drain provenance/cap design proceeding: posthelper/
prepaymentcommit CPS scalaractualBLACKassignedX, feasibleallocations, nullable
Payment/Record x_mana_spent, copies{}, oldNone; actualrecipient prelife/PW caps
AFTERreplacementplanning, creatureT readATGAIN inclwither (Oracleexplicitbefore
onlyplayer/PW). Coordinate carpetCPS; noinventedXcaps. Appsource notallfrozen yet.

Authoritative `/tmp/fyodor-twentysecond-inventory.json`: **28,026 FULL / 4,042 PARTIAL**,
commanders2,975/3,502.29promotions ZERO FULL losses versus21. All29 intended+5
unexpected verified: expected24 +RitesRefusal9PASS +SwatAway9(+30related)PASS +
ShivanSandMage/Timebender4PASS +RegenerationsRestored8PASS. Regenerationslast12
orders actualsac-first→GY/noextra vs card-first→exile/actualextraturn; Stifle
reflexiveafterexile proves noextra; noappchanges. StrictX27+67related94PASS.
RootfixedconfirmedSemester simultaneousMarch/SolRing entrytypebug aftercatalog:
conditionalextras nowfrozen AFTERentrycosts/BEFOREatomicmove, evenempty; pre-fix
probe showedwrongSolRingcounter; corrected22focus+107related129PASS actualexit0.
Corrected finalmypy444PASS36632CLOSED0; correctedRuff/diffPASS. Catalog91392/core89
55532/mypy6346 ALLCLOSED0. ALLROOTSESSIONS CLOSED. No re-audit needed forruntime
entryfix becauseparser/classificationunchanged. Updatedrootresearchentrycounterdoc.

RELEASED23 all6agents ACTIVE with explicit followup tasks:
- counter_damage:4 keyword/list counter choices ReluctantRoleModel/ElspethResplendent/
  InvokeAncients/DenryKlin, nativecounterbatch/tokenchoices; /tmp/counter-kind-choice-family.json.
- carpet_flowers:3 immediate reveal-hand manaabilities Metalworker/SacellumGodspeaker/
  Rosheen; /tmp/reveal-hand-mana-plan.md and ...-cards.json. Correct classification,
  aftertap effect reveal, nestedpayment CPS, zero-output/no mana-tapped event,
  whole-production replacement/bonus. Coordinate steelcasting/mana.
- temur_riders:3 until-you-exile-another linked permissions UnstableAmulet/FuriousRise/
  SuperiorFoes; /tmp/fyodor-next-linked-exile-plan.md +...-cards.json; exactsourceOID+
  originalplayer actualnewexile revocation, not prunablelistlength.
- flashback_choices:Aetherspouts/TolarianContempt APNAPtwo-phase topbottomplacement/
  privatepileordering +atomicMove percardpositions, /tmp/fyodor-aetherspouts-plan.md.
- palantir:NobleHeritage/TrueNameNemesis CR702.16k actualcontroller/owner provenance
  protection foundation; /tmp/noble-heritage-player-protection-plan.md +canonical
  /tmp/player-protection-cards.json. Noble originaltriggercontrollerbeneficiary,
  ownershipgrant vs control; TNN choices notcopiable; coordinate flashtargets.
- steel_hellkite:DrainLife/SoulBurn cappedactualdamage/life/pre-damageT +actualblack
  spentSPECIFICALLYonX provenance/allocations; designbeforebroadsolveredits,
  coordinate carpetmanaCPS. Do NOT assume currentstaticXsupportmakeswholecardsFULL.

ROOT23 scope reserved VigorMortis/AberrantReturn entrycounter extensions, researching
GraveBetrayal/MasterBiomancer onlyifbounded. Canonical `/tmp/fyodor-next-entry-effects-cards.json`.
NO ROOT23APP/TEST edits yet. Root scripts riders/effects.return_card fields owned.
Continue until allpartialcardsdone; userexplicitlyauthorizedsubagents and speed.
Preserve hugeexistinguncommittedtree; no commits/push/deploy. Historicalbelow.

## VERIFIED CHECKPOINT21 — BATCH22 RELEASED/ACTIVE

### BATCH22 FINAL AUDIT RUNNING — ALL APP SOURCES FROZEN

UPDATE: audit22/type/core ALL CLOSED0. Inventory **28,026FULL/4,042PARTIAL**,
commanders2,975/3,502;29promotions ZEROFULLlosses versus21. Five unexpected
promotions require collateral verification: RitesRefusal DONE9PASS; ShivanSandMage/
Timebender DONE4canonicalPASS; SwatAway DONE9+30related39PASS; RegenerationsRestored
steel ACTIVE canonicaltests. SteelstrictX final27own+67related94PASS allclosed,
actualcold included, sourcefrozen. Mypy444/core89/RuffPASS fromcentralaudit.

Root confirmed a real Semester simultaneous-entry corner after audit: with existing
Opalescence, MarchMachines+SolRing returning together must addcountertoMarch but
NOT Ring (614.12; otherarrivingstatic cannotaffectentrytype). Counteragent actual
pre-fix probe reproducedwrongRingcounter. Root REQUIRED runtimefix implemented
afterauditended: move_together resolves conditional entryextras afterentrycosts/
devour/life andBEFOREactualmove; caches evenempty _resolved_extra_counters;
postmove/simultaneouspreviews reuseexactpreentryresult. Root regression assertions
forMarch+Ring alreadyPASS, but first isolatedrun had accidentally misplacedother
test'stail NameError (testonly, fixed). Corrected129case finalentry suite ACTIVE
session97712 `/tmp/fyodor-entry-family-corrected-regressions.log`; polltrueexit.
Isolated14848 CLOSED1 solelyfixedtesttail. Allolder root checksessionsclosed.
Need finalmypy/Ruff afterruntimefix andRegenerations collateral before declaring
checkpoint22 fullyverified/releasing23. Runtimefix didnotalterparser/classification,
so existingcatalog countremainsauthoritative; nofullrescan neededunlessothercode
changes parseoutput. No new23appimports yet; plansbelow remainread-only.

LATEST22FIX STATUS: corrected root entry129PASS session97712 CLOSED0
`/tmp/fyodor-entry-family-corrected-regressions.log`. Final correctedmypy36632
CLOSED0 `/tmp/fyodor-twentysecond-corrected-mypy.log` all444PASS; correctedRuff/diff
PASS. ALL rootchecksessionsclosed. Research doc updated22focused+107related129.
Only pending22 item RegenerationsRestored collateral steel tests; actual lastcounter
ordering alreadyproved sacrifice-first→GY vs exile-first→exile; final add-counter
edgecase failed illegal-mode/target in test, agentinvestigating (noappbugconfirmed).
If steel confirmsfullgameplay, declare22verified and releaseprepared23scopes;
no catalog rerun needed for runtime-only entryfix (allclassificationunchanged).

Inventory91392 `/tmp/fyodor-twentysecond-inventory.json` +stem.log (-j2),
mypy6346 `/tmp/fyodor-twentysecond-mypy.log`, core55532
`/tmp/fyodor-twentysecond-core.log` expected89. POLL true exits; no app imports
until inventory ends. Ruff `/tmp/fyodor-twentysecond-ruff.log` PASS. Steel explicit
sourcefreeze after actual paid-copy TaleTamiyo X-menu, Atalya mode restriction,
TrainingGrounds minimum1 atX1/2, saved DimirGuildgate omittedcolor selfpayment
fix all passed. Its full25focus+solver/payment regressions stillfinishing.
No promised DrainLife/SoulBurn FULL: cappedlife/per-Xprovenance gaps untouched.
Root128PASS final/allclosed; all other22scopes finalized as below. Expected24
promotions (possibly collateral beyond expected Timecrafting/FuryCharm7family).

NEXT23 READ-ONLY preparations (do not start app scopes until audit exits):
counter4 keyword/list counterchoice family `/tmp/counter-kind-choice-family.json`;
carpet3 immediate reveal-hand manaabilities `/tmp/reveal-hand-mana-plan.md` and
`/tmp/reveal-hand-mana-cards.json` (classification, effect-aftertap, nested CPS,
zero-output no tapped-for-mana, whole-production replacement issues documented);
temur3 until-you-exile-another linked permissions `/tmp/fyodor-next-linked-exile-plan.md`
and `...-cards.json` (UnstableAmulet/FuriousRise/SuperiorFoesSpiderMan; don't use
prunable link-list length as epoch; exactsource+originalplayer duration);
flash Aetherspouts/TolarianContempt simultaneous top/bottom APNAP/private order
`/tmp/fyodor-aetherspouts-plan.md` requires2-phase atomic movement, not grammar-only;
palantir NobleHeritage/TrueNameNemesis player-specific protection foundation
`/tmp/noble-heritage-player-protection-plan.md`, canonical `/tmp/player-protection-cards.json`.
Scouts made NO repository app edits. Root next scope not reserved yet.

Batch22 root scope COMPLETE/STABLE: Recommission, Heroic Return, Teferi's Time
Twist, Semester's End exactOracle FULL. Native entry metadata now defers type
conditions until entering characteristics, preserving replacement ordering/copy
choices, and stores independent creature/PW conditional extras (Gideon Blackblade
gets both). HeroicReturn live attacking-caster discount reuses attacked_now.
Root final coherent128PASS (21focused+107entry/counter/search related), session54960
CLOSED0 `/tmp/fyodor-entry-family-final-regressions.log`; no callbacks added.
Initial rootfixture failures all corrected (wrong attack actor, absentJacefixture,
misplacedtesttail); priorchecksessions CLOSED. Rootdocsconditional-entry-counters.md.

Other22stables: counter5 +Timecrafting/FuryCharm collateral2=7FULL,104PASS;
reveal-count3FULL,155PASS; owner-library3FULL,144PASS; cumulativeMV2FULL,93PASS;
Ant1FULL,83PASS. Steel's strict-X4 still active tests/runtime edge verification.
Expected24 promotions if all scopes succeed: root4+counter7+reveal3+owner3+
threshold2+Ant1+strictX4. No audit started yet.
Interim mypy444session46382 CLOSED1 sole owner_library_choices annotationerror,
agentfixed nosemantics; rerun final aftersteelstable. InterimappRuffPASS, diffPASS.
Research owner-library/counter-removal/reveal-count docs moved from backend/docs/
research to root docs/research aftercompleted. Other agents now READ-ONLY scouts;
no new imported scopes until batch22 audit. Usercontinuation still applies.

Authoritative `/tmp/fyodor-twentyfirst-inventory.json`: **27,997 FULL / 4,071 PARTIAL**,
commanders2,974/3,502. Exactly11 expected promotions below, ZERO FULL losses.
Inventory68729 CLOSED0; finalmypy/Ruff46450 CLOSED0 (439 modules PASS);
core85828 CLOSED0 (89 PASS). All root sessions CLOSED. Onyx final17own+283related
=300 unique PASS, Plargg22focus+55related77PASS incl3cold. All batch21 intended
cards now canonically gameplay verified. Negative cast-origin162PASS preserved.
Root docs for Akiri/Ichormoon; Scholar/Glimmer/Onyx research moved from backend/
docs/research to root docs/research after their agents finished. No frontend edits.

Batch22 authorized/released: counter_damage owns five counter-removal observers
(Chandra FireArtisan, ProteanHydra, WatcherHours, RiftmarkedKnight, VeilingOddity);
carpet_flowers owns reveal-hand count first3 (ScentBrine, BrineSeer, RofellosGift),
NOT manaability followups yet; steel_hellkite owns strict colored-X payment
foundation first4 (CryptRats, ConsumeSpirit, CrimsonHellkite, Atalya), researching
exact cost reduction/as-though/Krrik semantics before broad solver edits; DrainLife/
SoulBurn separate capped-life/per-X-provenance gap, NOT promised FULL yet.
flashback_choices owns owner-choice top/bottom first3 Subtlety/AetherGust/
EndlessDetour +required exactOIDguard existing savedlibrarychoice; Aetherspouts/
Hinder/PowerPersuasion only after safe native foundations. temur_riders owns
cumulativeMV exile-until family TashaHideousLaughter/DreamHarvest (Capstone first
line only, unrelated paradigm gap remains). palantir preparing optional eachplayer
counter-on-owncreature family AgitatorAnt/NobleHeritage. Root researching entering
conditionalcounter family read-only; NO root batch22 app edits yet.

User insists on continuing to ALL partial cards done and explicitly requested
subagents/speed. Continue batch implementation; do not end at checkpoint. Preserve
all existing uncommitted work; no commits/push/deploy. Historical handoffs below.

## VERIFIED CHECKPOINT 20; BATCH 21 ACTIVE

Batch21 all app sources FROZEN for central audit. Inventory session68729 writes
`/tmp/fyodor-twentyfirst-inventory.json` and same-stem log (-j2). Final Ruff/mypy
session46450 writes `/tmp/fyodor-twentyfirst-{ruff,mypy}.log`. Core session85828
writes `/tmp/fyodor-batch21-core.log` (same8 modules, expected89). Poll each actual
exit; no imported edits until inventory ends. Interim mypy439 PASS after fixed
events owner_sel shadow and grouped-discard annotation.

Expected11 promotions: Akiri, Fearless Voyager; Ichormoon Gauntlet; Elspeth's,
Rowan's and Liliana's Talents; Professor Onyx; Scholar of New Horizons;
Brainstealer Dragon; Plargg and Nassari; Inquisitive Glimmer; Satoru Umezawa.
Root Akiri12 and Ichormoon8 focused PASS; attachment/defender41 and counterkind22
regressions PASS (earlier combined runs each had only subsequently corrected root
fixture failure, all related cases green). Root sessions closed. Research docs
akiri-equipment.md, ichormoon-gauntlet.md. Rowan required native exact-OID
departed-ability StackMemory snapshot to copy after Stifle; 19 own+85 related104
PASS. Scholar37 PASS, Glimmer41 PASS, Brainstealer12+all selected remaining160
across runs, Satoru11+111related122 PASS. Negative-origin162 PASS. Onyx17 focused
PASS incl2 cold, related still running; Plargg18 focused PASS, cold/related still
finishing. No claims of all cards done. All6 agents may scout READ-ONLY next
families while audit runs, no new scopes until release.

Authoritative corrected inventory `/tmp/fyodor-twentieth-corrected-inventory.json`:
27,986 FULL / 4,082 PARTIAL; commanders 2,971/3,502. Exactly 24 promotions and
zero FULL losses versus checkpoint 19. Corrected audit, mypy (434 modules),
core (89 tests), Ruff and diff checks all passed; all root checkpoint20 sessions closed.
All unexpected promotions received canonical gameplay checks. Rebound now uses
immutable physical cast-origin owner and current resolving spell controller;
Commandeer/Mindleech cases and exact exile identities verified (129 regressions).

Batch21 is authorized and active with six subagents: counter_damage owns remaining
three Talents; palantir owns Professor Onyx/grouped discard; steel_hellkite owns
Scholar of New Horizons conditional destination; carpet_flowers owns Brainstealer
Dragon; temur_riders owns Plargg and Nassari. Root owns Akiri's equipment removal
and aggregate equipped attack wording. flashback_choices completed the negative
cast-origin correction (162 checks passed) and is choosing another bounded gap.
Do not run full inventory until the batch stabilizes. Preserve all uncommitted work.
User explicitly requests parallel agents and continuation until all partial cards
are complete; do not stop at a verified checkpoint. Historical sections follow.

## TWENTIETH AUDIT ENDED — COLLATERAL VALIDATION + CONFIRMED REBOUND FIX ACTIVE

20catalog **27,986FULL/4,082PARTIAL**, commanders2,971/3,502. Compared19 exactly24
promotions ZERO FULLlosses. Inventory39270 CLOSED0; type57770 CLOSED0 all434PASS;
core40195 CLOSED0 **89PASS**; appRuff/diffPASS. ALLROOT20SESSIONS NOWCLOSED.
Classificationcountsverified, but final20checkpoint holdfor7additionalcollateral
gameplay andconfirmedruntimeReboundbug below. No genericnew21appscopes yet.

24promotions:16expectedbelow +VivienTalent +SIXWayenchantments (Pyromancer,
Cryomancer,Healer,Deathbringer,Warlord,Wildspeaker) +AvatarBurgeoningEchoes.
Vivien collateralDONE8canonicalPASS includes actualOracle top4LOOK/selectreveal
creatureORland→HAND/randomBOTTOM, fifthsentinel, nontokenownETBloyalty/AuraLKI;
no mill3 (rootinitialparaphrasewrong, corrected); noappfix. temurtesting first3
Ways; carpet other3Ways; steelAvatar. ACTUALWays are enchantments empowerJace+
globalcontrolledPWloyaltygrants, NOT Auras/nonPW-grants (rootpremisewrong corrected
beforetests). Avataractual landfall empowerJace2 +controlledPW-10landcounttarget
creaturecounters, no borrowedabilityclause. Eachagentfetchedcanonicalandtesting
actualrules; fixtures/docs/tests ONLYunlessbugnotify.

FlashconfirmedREALReboundcontrolbugwithactualNarset+Commandeer before/aftergrant:
stolenBolt wronglyexiles insteadownerGY. CR702.88a+109.5 YOUR=currentcontroller;
603.7f pendingcontroller=controllerwhenreplacementapplied. Extraoriginbug events
'fromyourhand' flattensto handcategory, wrongownerhandcanconsumeNarsetwatch.
RootAUTHORIZEDrequiredcorrection now20inventoryended: immutablecast_from_player
fact+owner-awarewatch/currentReboundkeyword&currentcontrolleratresolution, proper
pendingcontroller separateowner, oldsavefallback+exactOIDretained. Flashactive
app edits andcanonicalCommandeer tests. SenTriplets itselfPARTIAL; rootchecked
MindleechMass andSilentBladeOni BOTHFULL nativeopponenthandcasting; toldflashuse
actualsupportedone ratherthan injectedSenpermission. Probe/rulesplan
`/tmp/fyodor-rebound-control-review.md`. Need finaltype/coreafterchanges; rerunaudit
ifparseroutput/conditiongrammar changes (classificationlikelysamebutchecklosses).
No final20declaration until correctedknownbug+allunexpectedcollateralPASS.

Read-only NEXT21counterresearch remaining3Talents: Elspeth/Rowan loyaltyactivation
source=enchantedPW trigger, Liliana creature-damage-to-enchantedPW trigger. /tmp
only noappchanges. Othersnextscopes notassignedwhile20finalization active.

## TWENTIETH SOURCE FREEZE — FINAL AUDIT/CHECKS RUNNING

Latestverified19 **27,962FULL/4,106PARTIAL**, commanders2970. RootSTARTED20
inventory39270 `/tmp/fyodor-twentieth-batch-inventory.json` +stem.log (-j2), final
mypy57770 `/tmp/fyodor-twentieth-final-mypy.log`, core40195
`/tmp/fyodor-twentieth-core.log` same8modules expected89. ALLTHREEACTIVEmustpoll
andcheckexit. AppRufffinalPASS `/tmp/fyodor-twentieth-final-ruff.log`. ALLAPPSOURCE
FROZEN untilinventoryends. All20agents reported appstable, no pendingfixes.

All20verified scopes: root10command-emblemfocusPASS19781closed0; earlier9+52
loyaltyrelated61PASS46566closed0; new doc command-static-emblems.md. CounterTalent
17own+162related=179PASS inclREALhostOIDbugfixed optionalSnapshot.attached_object
capturedatleave, oldsavefallback, nonblinkhoststillvalid/newhostOIDexcluded.
TemurFIVEexert27own+183related=210PASS inclcold2; events.py localshadowtypeerror
prefinal8errors wasfixed exert_subject, scopedmypyPASS. Initialcentralprecheck
53290CLOSED1 onlythose8errors(434files), finalmypyaboveauthoritative.
CarpetPowerbalance22own/73uniquecombinedPASS acrossruns; flashCanoptek7+80=87PASS;
Narsetrebound15own+81related=96PASS incl exactexileOID beforeupkeep/afterpending/
offerresumes, sourcegone/counters/castzones/optionaldecline. Newrebound_objects
mapbackcompatible, pendingfreecastexactOIDguard; stalecountermarkerscleanup.
PalantirFOURregenriders27+125=152PASS; steelShadow12+84=96PASS.

Expected16promotions: FIVEexert; FOURregenriders; Powerbalance; CanoptekSpyder;
ThousandFacedShadow; TeferiTemporalArchmage; TeferiTalent; SaheeliFiligreeMaster;
NarsetTranscendent. Compare19 actualaudit andvalidateunexpectedcollateral before
declaringcheckpoint; don'tclaim20totals yet. Parent allold20sessionsclosed;
only39270/57770/40195active. Rootcurrentappclasses whitelistcast_limits loyalty/
cast_limit; permissions cost_modifier; designationssamekinds. Final10focus now
includesNarsetFULL afterflash completedseparate-2.

READONLYreviewduringfreeze assignedflash: verify authoritative Rebound 'fromYOUR
hand' and spellcontrolchange/owner-vs-controller nextupkeep semantics (actual
Commandeer) beforeassumingbug. /tmp only, NOappchangewhileaudit. This ispotential
existinggenericReboundedge, not yetconfirmed. Continueallcardsaftercheckpoint.

## NINETEENTH VERIFIED; TWENTIETH BATCH ACTIVE

LatestVERIFIED **27,962FULL/4,106PARTIAL**, commanders2970/3502. 19audit24promotions
ZERO FULLlosses; unexpectedKjeldoranHomeGuard now5canonicalgameplayPASS (actualcast,
attack/block/endcombatdesertioncounter/Deserter,extraCombatnostalehistory,DSboth
counter/token,sourcegone). NOAPPFIX. Finalmypy431PASS/core89PASS/Ruff/diffPASS;
ALLROOT19sessionsCLOSED0. Freeze RELEASED20; continueallcards, doNOT endatcheckpoint.

20 current ownership/results:
- Root commandstaticemblems: cast_limits controlledPWinstantloyalty definition
  planeswalker_only flag, commandemblems scan supports loyalty_rule/cast_limit;
  loyalty_rule currentPWtypecheck; designationsvalidator allows those+cost_modifier;
  permissions commandemblem scan supports cost_modifier besidespermission. Canonical
  command_static_emblem_cards11fixture. TeferiTemporalArchmage+SaheeliFULL,
  Narsetultimate works but -2 rebound delegatedflash. New9tests
  test_rules_command_static_emblems.py related46566 ACTIVE
  `/tmp/fyodor-command-statics-related.log` (own9+loyalty+wave19a). Initial3234
  closed1 testmanualJace noinitialloyalty, set3 helperfix; second25490closed1
  Sarkhan test wait_priority accidentallyresolvedownSolRing beforeloyaltytest,
  fixedhold_priority=True+assertstack. No gameplayappbug inthosefailures.
  RootscopedRuffPASS beforelatesttesthelper. Allroot19sessionsclosed, only46566active.
- counter_damage TeferiTalent: granted.quote+scripts.granted_ability share quoted
  bracketedloyalty+inneremblemapostrophe normalization; statics/language enchantedPW
  hostvocab, nestedpunctuation. Initial12canonicalPASS, finalemblemsmoke+guards/
  relatedpending. Agentinvestigating REALhostOID risk afterAuraLKI attachment uses
  physicalhostID; rootauthorized fixifactualrepro, no needaskpermission.
- temur_riders FIVE standaloneexertfoundation+Rohirrim: all5FULL; initial12focus
  +183relatedPASS, extended19active. Sharedexertevent nativeattack+cost paths
  snapshots actualtypes+actor; staticmarker permitsattackchoice; old linked
  exerted_self preserved. RohirrimnativepublicrevealexacteventEquipmententry/rest.
- carpet_flowers Powerbalance: initial19PASS, twentiethfree-X testdrivercorrecting.
  Nativeoptionalpublicreveal+face-awarefreecastMV compares eventLKI. Newopt-in
  exact_refs guards in freecast offerresume+nestedcastannouncement, explicitref
  libraryrevealcleanup default-handbehaviorpreserved. Finalrelatedpending.
- flashback_choices CanoptekSpyderDONE7focus+80selectors=87PASS, onlyselectors
  artifactANDcreature ORVehicle nativeunion/sharedquals; ownscopefrozen. NOWNarset
  -2 rebound support11focusPASS; native keyword+exactstackOID reboundmarker when
  boundfromhandwatchresolves, countercleanup. InvestigatingnativeoldreboundcardID
  reuse bug: newtypedmapexileOID backwardcompatible+pendingfreecastexactrefs needed
  bothbeforeupkeepandaftertriggeronstack, rootauthorizednecessaryfix. Coordinate
  carpetexact_refs guards; no blind newOID casts. No finalfreezeuntilguardsverified.
- palantir FOURregenriderfamily26canonical+95related=121PASS, sourcefrozen; extra
  variablecountercostrelatedrunning. Typedshieldprovenance/616 exactchoice,
  DebtIMMEDIATEtap/control vs3delayedtriggers; old anonymouscounts compatible,
  dynamicSkeletonScavengerscost uses native lockeddefined-X. BothcoldstagesPASS.
- steel_hellkite ThousandFacedShadowDONE12focus+84related=96PASS, only2scripts
  genericparsernormalizations (self-enter ifattacking; token-copytwo-sentenceentry).
  Nativecopy/attack_as choice unchanged, realninjutsu/LKI/reconnaissance/defender
  choices/nativeentryorigins/tax/save verified; sourcefrozen.

No20inventory yet; appsourceACTIVE. Nextfreezeafterroot/Talent/Powerbalance/
Narset/exertfinalchecks. Currentoldsectionsbelowkeep fullhistory.

## NINETEENTH AUDIT COMPLETE — ONE COLLATERAL GAMEPLAY CHECK PENDING

**27,962 FULL /4,106 PARTIAL**, commanders **2,970/3,502**. Inventory11160 CLOSED0
`/tmp/fyodor-nineteenth-batch-inventory.json`, compared18 exactly24promotions,
ZERO FULL losses. 23intended namesbelow plus **Kjeldoran Home Guard** unexpected
via combatcondition. counter_damage activelytesting realKjeldoran canonical
attack/block/desertion/token/exactcombatserial before finalcheckpoint declaration.
Appsource remainsfrozen until collateralpasses; other20scopes only/tmp prep.

Finalmypy99375 CLOSED0 all431sourcesPASS `/tmp/fyodor-nineteenth-final-mypy.log`;
core82046 CLOSED0 **89PASS** `/tmp/fyodor-nineteenth-core.log`;
appRuff/diffPASS. ALLROOT19SESSIONS NOW CLOSED. No testsfailed in finalcentralchecks.

Next20 assignments prepared: rootTeferiTemporalArchmage
`/tmp/teferi-loyalty-emblem-plan.md`; counterTeferiTalent (FOURgrammar gaps:
granted.quote loyaltyallow, quoted[-12] normalization, statics enchantedPW subject,
language.ref enchantedPW host vocabulary, nestedquote/player's apostrophe).
Rootownscast_limits+designations controlledPWinstantloyalty, coordinatecounter
granted.quote/hostentries. temur5standaloneexert `/tmp/fyodor-standalone-exert-plan.md`
+20canonicalfixture. carpetPowerbalance read-onlyprep active. flashbackCanoptek
Spyder `/tmp/fyodor-canoptek-spyder-plan.md` +fixture: bounded selector union
artifactANDcreature OR Vehicle, sharedanother/nontoken/controller quals, native
events runtimeunchanged. palantirFOURregenriders `/tmp/regeneration-rider-plan.md`
+8canonicalfixture+officialrulings: per-shield typedprovenance; Matopi/Scavengers/
Sentry delayedtriggers vs DebtLoyalty IMMEDIATEtap/control rider (official2008
ruling confirms); count-only savesbackcompatible. steelThousandFacedShadow
read-onlyprep active, noappchanges. RELEASEONLYafterKjeldoran collateralchecks.

## NINETEENTH SOURCE FREEZE — FINAL AUDIT/CHECKS RUNNING

All19 app scopes are complete and gameplay verified. Root STARTED frozen audit
11160 `/tmp/fyodor-nineteenth-batch-inventory.json` +stem.log (-j2); finalmypy99375
`/tmp/fyodor-nineteenth-final-mypy.log`; core82046 `/tmp/fyodor-nineteenth-core.log`
same8modules as18 (89 cases); appRuff finalPASS `/tmp/fyodor-nineteenth-final-ruff.log`.
ALL THREE ROOT SESSIONS ACTIVE mustpoll/write_stdin and checkEXIT. AppsourceFROZEN
untilinventorycloses; tests/docs allowed. Latest VERIFIEDcatalog still18
**27,938FULL/4,130PARTIAL**, commanders2969. DoNOT claim19totals untilaudit.

Final auto-regen PALANTIR25own+69related=94PASS including2NEWPROCESS effect+SBA
resumes, APNAP activep2 simultaneouschoices, recurringfinite/shield/umbra
alternatives and boardwipe/Aura simultaneouslydoomed, no-regen, zeroT, indestructible.
Withcarpet14focused/175combined actorTAPPOWER regression, all3canonical FULL.
Noappfixpending, allagentsstable. Researchmovedfrombackend/docs to rootdocs for
clockwork-counter-ceilings, automatic-regeneration, tamiyo-target-group-watch.

Nineteenth intended/promotions-to-check: Alandra,Worldsoul,Animist,Quilled,
Twinferno (5); SIXDragonreveal (11); FOURClockwork+Daredevil (16); WrennRealmbreaker/
WrennSix/Jaya (19); THREEautoregeneration (22); TamiyoFieldResearcher (23).
Actualauditmayaddcollateral; compare18 zeroFULLlosses and independently validate
any unexpectedpromotions beforedeclaringcheckpoint. Allper-scope resultsbelow.

Nextbatch20 preparation ONLY: root `/tmp/teferi-loyalty-emblem-plan.md` (Teferi
TemporalArchmage nativeinstantloyalty permissionemblem, currentPWtypefilter),
temur `/tmp/fyodor-standalone-exert-plan.md` +20canonicalfixture
`/tmp/fyodor-standalone-exert-cards.json` (fiveexertwatchers, sharedgenericexertevent
from attack+costpaths; Rohirrim separatepublicrevealEquipment-attachtotheevent
object). NO20appchangesyet. Continueafteraudit, doNOT endatcheckpoint.

## EIGHTEENTH FULLY VERIFIED; NINETEENTH BATCH ACTIVE

Checkpoint18 final **27,938 FULL/4,130 PARTIAL**, commanders2,969/3,502,11promotions
ZERO losses. Both collateral now independently verified: Koth6 and MuYanling6
canonical gameplay PASS, no appfixes. Nalfeshnee14+53related=67PASS final. All root
18sessionsclosed0 except initialtypecheck fixed and initialtesthelpererrors
documentedbelow. Final appmypy427PASS, RuffPASS, diffPASS; core89PASS; additional
protection85PASS; per-scope resultsbelow. Appfreeze RELEASED after validation.

NINETEENTH active ownership: counter_damage WorldsoulRage (selectorshandand/or,
languageexactXreanimation, effects.return_choice zero shortcircuit), carpet_flowers
AnimistAwakening (parser leaf binds landed refs then mastery nativeuntap),
palantir AlandraSkyDreamer(events fifthdraw +language self/group union),
flashback_choices QuilledGreatwurm(permissions removinggerund +costs fixed
amongcounter additionalcost), steel_hellkite copy_each originalOID prohibition
bugfix (actual Zada/SeeDouble, no newcard); root Twinferno.

Root Twinferno appchange scripts._watch_next_cast regex adds equivalent Oracle
'when you cast your next...' order to native 'when you next cast...'; correct
a/an article before existing events parse; existing native thisturn/once watch,
copyretarget/cost/stack unchanged. Canonical8fixture; newtest_rules_twinferno.py
7PASS52238closed0 `/tmp/fyodor-twinferno-final.log`; added8th actual retargetp3,
now related run80308 ACTIVE `/tmp/fyodor-twinferno-related.log` (new8 +existing
wave7r and31d). Earlier33139closed1 onlymissingpriority onopponentturn, helper
wait_priority nowfixed; expanded4771closed0 sixcases. ScopedRuffPASS before8th.
CoverageactualTwinfernoFULL. NO nineteenth inventory started; batch sourcesactive.

Nineteenth largerbatch expanded: flashback_choices SIX optionalDragonreveal cards
(Scorn/Orator/Roar/Prerogative/FoulTongue/Scaleguard), native REVEAL_FROM_HAND cost
plus immutable PaymentRecord subtype facts atcast; initial16PASS, expanded23run.
counter_damage additionallyFOUR Clockworkcreatures: exactcombat attack/block
history plus capped 'put up to X counters ... no more than N' (WotCrulings in
research). palantir additionallyTHREE regenerate-ifdestroyed family (Mossbridge/
KnightHolyNimbus/ClergyHolyNimbus) investigating, not yetstable.

Already stable19scopes: Alandra13+92related=105PASS; Worldsoul14+88related=102PASS;
Animist13 +112related=125PASS; Quilled9+92related=101verified after1oldrawmanaassert
fixed. No newaudit until expandedfamiliesdone.

Parent Twinferno8 new PASS within combined run21616closed1; one obsolete manual
negative in wave31d now promotes thanks counter's newClockworkcombatcondition,
ownervalidating realDaredevil beforeupdatingnegative. Retargettest found genuine
missing watches.join_retarget recognition canonical 'cast your next' wordorder;
FIXED regex in watches._COPY_RETARGET so both futurecopy+retarget deferredtogether.
Earlier80308closed1 missingretarget now superseded; debug90347closed1 samebug,
bothrecorded. New testincludes actualp3retarget +assert savedwatchmarker present.
Root docs/research/twinferno.md written; moved agent newSilverFur/Quilled/Nalfeshnee
researchdocs from backend/docs/research to canonical rootdocs/research.

Root additional NINETEENTH scope PERMISSION EMBLEMS stable: designations accepts
static permission, permissions._all_table_statics includes genuinecommandemblems
ONLYfor staticpermission. Native grantfilter/controller/zone/payment/timing remain.
Actualcoverage WrennRealmbreaker,WrennSix,JayaBallard now FULL; Tamiyoemblem now
executable butfirstloyalty stillPARTIAL (flashbackassigned itsnativeboundwatch).
Canonical9fixture wrenn_emblem_cards; tests/test_rules_wrenn_emblem.py12 cases
plus151relatedpermissions/wave30q/wave17c =163PASS log
`/tmp/fyodor-permission-emblems-related.log`, session79998 needsclose. Prior6PASS
77929closed0; initialexpanded48355closed1 onlyunique-costautochoose assumption
inWrennSix test fixed (actualdiscardassertretained), now allpass. ParentRuff
permission/designations/newtestsPASS beforelasttests; no gameplaybug.
Research docs/research/permission-emblems.md added.

Dragonreveal family final27own+176related=203PASS; doc moved rootresearch.
counter Clockwork initial13PASS, capping/nativecombat/damageadditionalcasesactive;
oldmanualnegative Daredevil validated positiveactual2attacks→sacdraw thenowner
updatingnegative. Palantir THREE automaticregen coreinprogress; carpet owns its
Nimbusopponentactor +MossbridgeTroll TAP_POWER side. Newrolesauthorizedsamebatch.
Root all earlier sessionsclosed; pending79998 (finishedlog163PASS) only.

LATER19 progress: 79998CLOSED0 permissionemblems163PASS. Precheck appmypy431PASS
37906CLOSED0 `/tmp/fyodor-nineteenth-precheck-mypy.log`; appRuff/diffPASS. Sources
changedafterprecheck (Tamiyo/auto/APNAP), finalmypyneeded atfreeze. RootscopedRuff
newtests/scripts/watches/permissions/designationsPASS. Allrootexecsessionsclosed.

Clockwork FINAL23own+227related=250PASS, plus4exactFULL+nativeattack tests PASS.
`/tmp/fyodor-clockwork-regressions-final.log`; distinctnew cold NUMBER resume
passed. Fixedfinal cap maxchoice=X (notroom) because reducingreplacement may make
largerchoicenecessary; finalceil applies AFTER native replacementorder, exactOID.
Daredevil collateral actual2crewattacks→sacrifice/draw PASS, obsoletewave31dnegative
removed. Root earlierTwinferno combined157 had156PASS/1obsoleteDaredevilnegative;
currentowner'srelatedsuiteincludes corrected31d PASS, so no Twinferno appbug.

Carpet Nimbus/Troll14own within175combined PASS; originalcontroller/opponents,
hints/Fetters/TAP_POWER signed sums, sourcealreadytapped tests PASS; ownappfrozen.
Palantir AUTO-REGEN15+newcold/multiplayer/effect+SBA tests active, onlyholdout
beforefreeze. Initial2testdriverfailures corrected (Regenerate1G; Dismember
explicit life_symbols=[]). APNAP choiceordering added; no otherappscope pending.

Flashback Tamiyo+1 FINAL7own+112related=119verified: initial118PASS/1trample
testdrivernegative corrected native divide_damage NUMBER amounts, thenall7newPASS.
New target_group_watches leaf binds up-to2 native targetrefs to untilnextturn
watch; watches on_facts source_batch marker joins per-source damageevent so
tramplemultiple recipients draws once/source/event, double strike draws twice.
Actual Tamiyo now FULL (parentemblem already tested). Sourcesfrozen.

Steel copy_each lastknownOID prohibitionbug FIXED: explicitcan'tcopy is no-op,
notmanual; bothactualZada/SeeDouble original-live/countered-original2PASS plus48
existingcopyregressions =50verified. Sourcesfrozen. Nalfeshnee was18scope.

Nextbatch20 read-only prepared: root `/tmp/teferi-loyalty-emblem-plan.md` exact
controlledplaneswalker instantloyalty static+commandemblem scan; temur standalone
exert family5 prepared. Existing exert_attack nativechoice onlysupports linked
Whenyoudo; standalone needs marker and centralgenericexertevent fromboth attack
and costs, thenseparatetriggers. Rohirrimextra revealEquipment/attachedleaf.
temur preparing/tmpplan+fixture, NO repo edits yet. Hold allnewscopesuntil19audit.

## EIGHTEENTH CATALOG AUDIT COMPLETE — COLLATERAL GAMEPLAY CHECKS ACTIVE

**27,938 FULL / 4,130 PARTIAL**, commanders2,969/3,502. Inventory86379 CLOSED0
`/tmp/fyodor-eighteenth-batch-inventory.json`, compared seventeenth: exactly11
promotions, ZERO FULL losses. Nine intended: WeddingRing, DragonfireBlade,
LilianaDarkRealms, RalCracklingWit, ArmoredSkyhunter, PemminAura, Nalfeshnee,
SilverFurMaster, CanopyGargantuan. Two collateral from nested-quote emblem grant:
KothHammer and MuYanlingSkyDancer. counter_damage now independently testing
Koth actualultimate; palantir MuYanling; keepappstable untiltheir results.

Finalmypy58594 CLOSED0 all427sourcesPASS
`/tmp/fyodor-eighteenth-batch-mypy-final.log`; appRuffPASS final log same stem
ruff-final, diffPASS. Initial35174closed1 only5Skyhuntertyping errors fixed by
owner asserted d.resume nonNone/selected guard, scopedmypyPASS, no behaviorchange.
Core89PASS60129 CLOSED0 `/tmp/fyodor-eighteenth-core.log` (privacy/decision/history/
collections/offline/snapshot/migration/reviewcore). Additional85protectionrelated
PASS79587closed0 `/tmp/fyodor-dragonfire-protection-related.log`.
Dragonfire25focus+equip-related16974closed0. Parent allsessions CLOSED now.
Nalfeshnee9focusedPASS beforeaudit; ownerfinishingadditionaltests/regressions.

Nextbatch PREPARED ONLY /tmp: Alandra(palantir `/tmp/alandra-plan.md`), WorldsoulRage
(counter `/tmp/worldsoul_rage_test_plan.txt` +fixture+draft), AnimistAwakening
(carpet `/tmp/animist-awakening-plan.md` +fixture+scaffold), QuilledGreatwurm
(flashback `/tmp/fyodor-quilled-greatwurm-plan.md` +fixture). ParentnextTwinferno:
native _watch_next_cast handles equivalent 'When you next cast an instant or
sorcery spell this turn...' fully; only canonical 'When you cast your next ...'
word-order gap. Normalize bounded grammar preserving existing watch native
once/this_turn/copy+retarget. NO nextbatch edits yet. Continue autonomously,
userasked faster via subagents; do NOT end at checkpoint.

## SEVENTEENTH VERIFIED; EIGHTEENTH BATCH ACTIVE

Latest complete catalog audit: **27,927 FULL / 4,141 PARTIAL**, commanders
2,969/3,502. `/tmp/fyodor-seventeenth-inventory.json` completed exit0 with exactly
Ringsight promoted and no FULL losses. Eleven Ringsight tests passed; 144 related
cases verified after correcting one old raw-mana-storage assertion to mana_pool.
Mypy passed all 424 sources; Ruff and diff checks passed. All seventeenth sessions
closed. Sixteenth audit likewise completed with Aetheric Amplifier as sole
promotion, no losses, 19 focused and 123 related tests verified.

User requested faster progress: batch multiple card scopes before full inventory.
Agents resumed on NEW scopes: Wedding Ring (carpet_flowers), Pemmin's Aura
(palantir), Canopy Gargantuan (counter_damage). Parent Ral, Crackling Wit:
cast_limits command-emblem spell_keyword scan + designations validator support;
canonical fixture and six gameplay tests passed, seventh fresh-process test
running session53663 `/tmp/fyodor-ral-final.log`. Related emblem50 and cascade17
passed sessions57993/69731 both closed0. Mypy424 passed64612 closed0 before agent
new changes. Parent must collect final focused test, rerun Ruff; no eighteenth
inventory yet. Sources are intentionally unfrozen while parallel scopes proceed.

Parent later completed Ral7 focused incl NEWPROCESS savedemblem→castSolRing→Bolt
storm6damage (53663closed0). Added language._emblem bounded normalization of
has/have singlequoted nested grantedability to doublequote, so Liliana ultimate
uses ordinary native grant scanner without new runtime. Canonical7 fixture,
Liliana4 emblem gameplay tests (basicSwamp two native manaabilities /4black;
foreign/nonSwampexcluded; Urborg currenttype and BloodMoon; currentcontrol) passed
with Ral7 and relatedemblem/cascade: **74 PASS**, session23103closed0
`/tmp/fyodor-emblem-batch-final.log`. Earlier79131closed2 collection transient
Skyhunter syntax (now fixed), no tests run, superseded by74PASS. RalRuff passed,
Liliana+languageRuff/diff passed before agentnewchanges. Palantir owns Liliana±X
parser label fix alongside Pemmin (separatetestmodule), source still active.
Additional new agents: flashback_choices Silver-Fur Master; steel_hellkite
Nalfeshnee. All seven team slots now active, parentintegrates/audits.

Eighteenth additional stable scopes: Dragonfire Blade (parent) now FULL via
statics.keyword_line supported hexproof-from grants + cost_changes bounded
target_colors own-equip reduction using existing selected-target pipeline.
Canonical9fixture,10new+15targetcounterequip=25PASS session16974 log
`/tmp/fyodor-dragonfire-final-related.log` (needsclose). Earlier9focus67058closed0;
initial75005closed1 tests incorrectly matched 'Equip' inside 'Equipped' corrected
needle 'Equip {4}', no appbug. AppRuff PASS, mypy35174 running
`/tmp/fyodor-eighteenth-batch-mypy.log` (mustcollect). New researchdoc written.

Agent stable reports: WeddingRing11focus+130related=141PASS, ownRuff/diffPASS;
CanopyGargantuan12focus+95related=107PASS, ownRuffPASS; ArmoredSkyhunter14focus
(including2coldNEWPROCESS)+78related=92PASS, ownRuff/compile/diffPASS;
SilverFurMaster6focus+116related=122PASS ownRuff/diffPASS; Pemmin8+Liliana9new
and71related=88uniquePASS after correcting2old rawmana asserts to mana_pool;
palantir collecting full71rerun42446. Nalfeshnee appstable but focused gameplay
NOTYETVERIFIED; steel actively finishing, hold audit until focuspasses.
Other agents sources frozen, no eighteenth catalog audit started yet.

Ringsight changes only selectors.py: highest-priority suffix "that shares a
color with a legendary creature you control" reads current controlled legendary
creature colors dynamically; native Ring-bearer becomes legendary before search.
Tests include two legends, colorless/no bearer, opponent/noncreature exclusion,
actual Bolt removing a legend before resolution, multicolor and devoid, private
search/reveal/shuffle and legal failure to find. Canonical13 fixture.

## SIXTEENTH SOURCE FREEZE — AETHERIC AMPLIFIER

Latestverified15th27925FULL/4143PARTIAL2969commanders,all15sessionsclosed0 (details
below). 16thadds newplayer_counter_doubling.py exactgrammar 'Double the number of
each kind of counter you have.' emitsdouble_player_counters who=you, runtimeall
positivePlayer.resources exceptspeed, native replace.put_counters with original
effects._then(ctx,e). scriptsparsehook+effectsEAGERPRIMITIVES registration. Modal
header/sorcerygate/permanentdoublemode/manaabilityalready supportedunchanged.
Canonical9fixture, newtest_rules_player_counter_doubling.py19PASSinclcoldNEWPROCESS
savedmodalability→two independentcounterkindreplacementchoices→energy10/XP7;
mixenergy/XP/poison/rad+speedexcluded,zerocountersstillpays4/taps,ownVorinclex9/
opponent4/DS6not9/Solemnity3/Melirapoisononly,poisonSBA,sourcecontrolchange,
mode0permanentcharge+shield, sorcerygateatomic,all5mana colors. Focus71334closed0
`/tmp/fyodor-player-double-cold-final.log`; earlier18PASS66695closed0. Initial
60136closed1testinventedset_mana actionfixedtoclear_mana.
Mypy424filesPASS12279closed0 `/tmp/fyodor-sixteenth-mypy.log`. App+newtest+speedRuff
PASS,diffPASS. Related36604closed1 `/tmp/fyodor-player-double-related.log` total123
cases122PASS/oneoldraw .mana assertion in speedRacewaytest. Existingprovenancemana
storedasunits (unchangedfromearlierbatches),fixedONLYassert toexistingmana_pool
helper. Exactfixed82721RUNNINGlog`/tmp/fyodor-player-double-speed-fixed.log` says1PASS
needsclose. No appfix foroldtest. Record123verifiedafterclosingfixedcase.
Inventory18923RUNNING `/tmp/fyodor-sixteenth-inventory.json` +log -j2. APPSFROZEN
untilends. docs/research/player-counter-doubling.md written. Skillavailablelist
nowemptyagain butpreviousskillalreadyread/setupconfigcomplete,no blocker.

Nextreadonly17Ringsight canonical11fixture `/tmp/fyodor-ringsight-cards.json`.
NativeRingtempts alreadyFULL,missingselector 'card that shares a color with a
legendary creature you control'. Add specific@suffix atFRONT (_SUFFIXES.insert0)
so inner'youcontrol' isn'ttakenaslibrarycardcontroller; extras marker
shares_color_legendary_creature_you_control. matches runtime existential current
BFcontrolledlive creature+Legendary+nonemptycolorintersection withcandidatecard.
Readderivedcharacteristics so newRingbearerlegendary fromprecedingtemptcounts,
colorlesssharesNOcolor; opponentlegend/noncreaturelegend/commandzoneexclude.
Native librarysearch/reveal/shuffle untouched. TestactualRingsightUB1→temptchoice
→search/currentcolorsunion, nolegenduntiltempt,failtofind/privateview/replayJSON,
multicolor/changinglegendbefore resolution. No17app edits yet.

## FIFTEENTH VERIFIED — CONTINUE LOCAL SIXTEENTH

Latest `/tmp/fyodor-fifteenth-inventory.json`: **27925FULL/4143PARTIAL**, commanders
2969/3502. ExactlyFangsKalonia promotion, zeroFULLloss vs14th27924/4144 (Koglaonly,
inventory55404closed0,core85PASS6064closed0,related103PASS56029closed0,new11PASS,
mypy422PASS22052closed0). ALLparent14sessionsclosed. Sourcesreleasedfornextwork.

15th Fangs nativeparser/newreceived_counter_doubling.py plus scripts/effects
registration. Native add_counters did/reflex probe beforefirstput; secondprimitive
selectsamecurrentOID/creature/+1increase, puts currentcounteramountvia native
replace.put_counters with ORIGINAL effects._then(ctx,e). Initialnestedcall to
effects.double_counters lostpausability atsecondinstruction (realtestfound6vs10);
fixedto directnativepipelinewhilepreservingdescriptor. No newcallbackhandler.
All15canonicalcases PASS `/tmp/fyodor-counter-receivers-expanded-final.log`
session58212closed0 inclcoldNEWPROCESS resumeatfirstreplacement→newprimitive→
secondindependentchoice→10counters/replayJSON, normal/overload,existingcounts,
DS6/Scales5/Solemnity/opponentVorinclexnoactualreceiver, Mirranprotection green
normalrejectedoverloadhits, oppositecounterSBAafterBOTHinstructions. Earlier13
final44902closed0,first11passed7291closed1secondpausebugfixed,12fixed34321closed0.
Related204PASS89581closed0 `/tmp/fyodor-counter-receivers-related.log` (18ecasting,
5hcounters,7ccounters,Earthbender11). Mypy423PASS78969closed0; Ruffallapp+testPASS,
diffPASS. Inventory72877closed0. No activeparenttests/mypy/inventory remain.

Next16 AethericAmplifier read-onlyprep `/tmp/fyodor-player-counter-doubling-cards.json`.
ActualOracle firstT:addanycolor FULL; modal4T headerChooseone.Activateonlysorcery
ALREADYnative supported. Missingonlysecondmode 'Double the number of each kind of
counter you have.' Nativepermanentdoublealreadyworks, allmodesfailheadercoverage
becauseplayercountermodeunparsed. Addboundedexactparser→double_player_counters
who=you; runtimePlayerState.resources allpositiveEXCEPTspeed(non-counter), native
replace.put_counters tuples(pid,kind,currentamount), byabilitycontroller, original
_then descriptor forpauses. EAGER register effects. No newcallback. Testallmixed
counters/zero/speedexcluded/poisonSBA/ownvsoppVorinclex/Laezel ordering/native
mode0permanentmultikinds/sourcecontrolchange/tap+mana4+sorcerygate/save/replay.
No16 appedits yet. All6agentsquotaexhausted, parentsolo. UserrequiresALLcardsdone,
keepgoing,no commits/push/deploy,preservemassiveexistingtree.

## FOURTEENTH SOURCE FREEZE — KOGLA/YIDARO

THIRTEENTH VERIFIED27923FULL/4145PARTIAL, onlyMultiversalPassagepromotionzeroFULLloss.
Final29focus+shockPASS, chosen155relatedPASS, corrected40entry/copy34679closed0,
layers61PASS86769closed0, finalmypy42217407closed0,Ruff/diffPASS. Incorrectearlier
37244zero-tests explicitlynotcounted. No live13sessionsremain.

14thnativeKoglaYidaro implemented: PaymentRecord.discarded_objects default[],
cost_payment.pay storesactualnewOIDafterDiscard, effects._cards
cost_discarded_self readsstackpaymentrecord+sourcecard+yourGY+exactOID.
scripts._define activatedcost-awarebodyrewrite ofShuffle(thiscard/~)intoyourlib
FROMyourGY onlyselfDISCARD; requireexactlyoneparsedselfshuffle, replaceitwith
return_card tolibrary_top +unconditionalshuffle_library you. CR701.24c always
shuffleevenifsourcegone. Native abilitycopy_payment_alias deepcopiesnewfield.
11canonicalPASS `/tmp/fyodor-discarded-self-final.log` session93176closed0;
zero/oneoptionalart/enchanttarget,pay4mana+discard, actualOoze, Stifle,
Ringscopy2draws/shufflessourceonlyonce, exactoldGYOID, RIP, alltargetsillegal.
First8PASS30892closed0; expanded93292closed1testsetupassertstack1 ignoredRings
trigger2, fixedconditionalsize. First20286closed1requiredtarget_counts[1]for
optionalgroup whenpassingtargets; testfixedtonativepayload, notappbug.
Mypy22052closed0 422filesPASS; Ruffallapp+testPASS,diffPASS. Related56029 RUNNING
log`/tmp/fyodor-discarded-self-related.log` shows103PASSneedsclose (specialpayment,
manaCPS,coldpayment,cyclingGY,expandedcycling). Core6064 RUNNING
`/tmp/fyodor-fourteenth-core.log` same85modules. Inventory55404 RUNNING
`/tmp/fyodor-fourteenth-inventory.json` +log -j2. AppFROZENuntilinventoryends.
docs/research/discarded-source-shuffle.md written, canonical9fixture.

Next readonly candidateFangsKalonia: native `_did_counters_up` with e.did+'reflex':
True captures exactbeforecounters inctx.refs[binding].counters_up, e.kind inprobe.
Can boundedparser support targetcreatureyoucontrol AND overload-each variant,
emitnativeadd_counters+newdouble_received_counters primitive. Newprimitive reads
probe actualcurrentOID +counterincrease then binds exactconfirmedreceivers and
delegatesnativedouble_counters (pause/savereplacement supported). Guard different
zone/incarnation, Solemnity/half-to0 noactualreceiver no doubling existingcounters.
DS initial2 then doublingadds4 =>6not4; Hardened initial2 then adds3=>5. Overload
replaces'target'with'each' inprintedtext; matchingbothvariants necessary. Existing
nativecounterreplacements onlyadd/mul/half, no redirection currently. Needactual
normal/overload, opponentomitted, existingcounters, counterreplacementpause,
replay/JSON. Do noteditappuntil55404finishes. Continueallcards, nosubagentsavailable
(usagequota), nocommits/push/deploy.

THIRTEENTH finalmypy17407 CLOSED0 422filesPASS; focus29/CDAcopy PASS62908closed0.
IMPORTANT37244 typesregressions CLOSED5 zero-tests because parent selected
nonexistent test_rules_layers.py. Collect85233 CLOSED4 confirmsmissingfile.
NOTaPASS. Corrected34679 running existingwave5f_types_entries+review22a log
`/tmp/fyodor-chosen-land-types-regressions-fixed.log`; separate reallayerfiles
wave22a_layers+wave30o_layers running session(nexttooloutput), log
`/tmp/fyodor-chosen-land-layers-regressions.log`. Inspectexits/counts beforefinal
checkpointclaim. Inventory57099previouslyclosed0 andpromptonlyfollowupdoesn't
changecoverage; finaltypes422/RuffPASS. NextKogla nativecopying._payment_alias
deepcopiescostrecords, so discarded_objects fieldwillnaturallyfollowabilitycopies.
IMPORTANT701.24c shufflelibraryevenifcardleftGY; emit native return_card to
library_top forcost_discarded_self followedby shuffle_library you, not native
to_library(whichonlyshufflesownersofstillpresentcards). Native return_card
library_top setsfirstthenimmediatelyshuffle no interveningpriority.

## THIRTEENTH CHECKPOINT PENDING FINAL TYPES REGRESSIONS

Inventory57099 CLOSED0 `/tmp/fyodor-thirteenth-inventory.json`:27923FULL/4145PARTIAL,
exactMultiversalPassagepromotion, zeroFULLloss. Runtime-onlyUIpromptfix afteraudit
routesengine.play_land lifechoice through replacements.choice_prompt; derivedname
usedforVesuvalandcopyprompt. Parser/coverageunchanged bypromptfix. Final22focus+
7existingShockchecks **29PASS** `/tmp/fyodor-chosen-land-copy-final.log` session62908
CLOSED0. NowVesuvacopiesrulesnotchoice, independentForestvsIsland, accurateforced
tappedprompt, declineentersTapped allPASS. Earliercopy89018CLOSED1 UIpromptonly.
Finalmypy17407 RUNNING log`/tmp/fyodor-thirteenth-mypy-final.log` says422PASSneedsclose.
Types/copy/entryregressions37244RUNNING log`/tmp/fyodor-chosen-land-types-regressions.log`
modules wave5f_types_entries,review22a,layers; noresults yet. 155olderchosenregressions
31361closed0, fullapp/newtestRuffPASS/diffPASS. Candidate14Kogla readonly below.

Kogla investigation: cost parserALREADYsupportsDiscardthiscard/from_hand, missing
BODY ShufflethiscardintoyourlibraryFROMGY. Native to_library self usesoriginal
sourceOID (hand), cannotfindcost-discardedGY incarnation. Need boundedcost-aware
bodyrewrite+exactcost-discarded-object record (newPaymentRecord.discarded_objects
default[]; cost_payment.pay DISCARD recordsactualnewOID aftermove). effects._cards
cost_discarded_self analogous cost_exiled_self usesctx.stack_id→payment, filter
record.discarded/sourcecard/currentGY+OID. Then activationparser rewrites
Shuffle~intoyourlibraryfromyourgraveyard into normalShuffle~intoyourlibrary only
ifcost.from_hand andselfDISCARD; afterparse remapthatto_libraryself to
cost_discarded_self. Mustnotremapallsourceeffectsorstealotherdiscardedcards.
No production14edits yet. Need realgameplay0/1target,fizzleifalltargetsillegal,
actualartifactdestruction, sourceexiled/leave-returnnewOIDdoesn'tshufflebutdraw,
RIP, nativeStifle, paidmana+discardCPS/replayJSON. Avoidnonexistent_filetestnames.

## THIRTEENTH ACTIVE — MULTIVERSAL PASSAGE / SOURCE FREEZE

Last verified27922FULL/4146PARTIAL12th. Parent solo; allsubagentsusagelimited.
Current inventory57099 RUNNING `/tmp/fyodor-thirteenth-inventory.json` +.log -j2;
do noteditappuntilends. Thirteenthsource currently MultiversalPassage additions:
- chosen._ENTERS_LIFE +choice_head +enters_with_life, scripts.define_replacement
  jointnativeenters_choice definition life2/pay_life_or_tapped=True. chosen-type
  discoveryseeshead, namedchoicesfirst+nativepay second.
- replacements._entry_plan acceptscombinedflag andoffersoptionalpayevenifalready
  enteringtapped; choice_prompt adds accurate stays_tapped prompt.
- statics exact '~ is the chosen type' →staticchosen_land_type/chosentype=land.
  New layers.subtype_cdas applies ownchosenlandsubtypeCDA aftercopiablevaluesand
  beforeotherlayer4 effects, native with_gained_mana(...True) givesintrinsicmana.
  group_layers._Solver uses samebaseCDA. Copiablefunctionunchanged;choicesnotcopied.
  CDA604.3a/613.2; Dryad addsfivebasictypes afterthisregardlesstimestamp.

21canonicaltests PASS `/tmp/fyodor-chosen-land-final.log` session67836 needsclose:
all5typespay/decline+native mana, BloodMoonprospectiveentry,noBasic supertype,
Spelunking2options, life1/PlatinumEmperioncan'tpay stillchoosestype,
YasharnDOESallowentrylife(nonspell/nonactivation), Dryadbefore/after5types,
actualReclaimersacForest→searchPassage→choosetype→maypay2evenentertapped.
InitialReclaimerfailedtestbecausePassagehadbeendrawn advancingturn4; explicitly
putbacklibraryBEFOREactivationfixed. Yasharninitialtestwrongrestrictionfixed.
Broader155existingchosen/shockregressions PASS31361closed0. Mypy422PASS68228closed0.
Allapp+newtestRuffPASS,diffcheckPASS. Initialsessions81523/72949 closed1 (first
noimplementation oflayer4 chosen subtype, secondmissinglocaltype_staticsimport),
41488closed0 initial14PASS. Expanded30245/40961closed1testerrorsabove.

NEW Vesuva testsourceonly (samefile) session89018 needsclose FAILEDsolelyprompt:
copyentersTappedandchoosesOWNForest, but engine.play_land bypasses
replacements.choice_prompt andcalls shock_prompt directly soignoresstays_tapped.
NEEDED afterinventoryends: route engine.play_land lifequestionthroughnative
choice_prompt, preservingderivedcopyname (choice_prompt lifebranch should use
plan.ch(card).name orcard.name forcopiedVesuva). Currentassertat
test_vesuva_copies_rules_but_makes_its_own_type_choice line170 expects'tapped either
way'. Then reruntest22+existingcopy/entry/regressions+mypyRuff/finalinventory
consistencycheck. Do notweakenassert. Sourceasoffreeze otherwise21PASS.
Canonicalfixture13cards (includesVesuva/Exploration/Elvish/Ghostly/Platinum);
docs/research/chosen-land-entry-life.md written. No newcallback/registry.

Next rootreadonly KoglaYidaro: discardselfactivation missing familyactivationcost,
body Destroyupto1artifact/enchant;shufflethiscardintoyourlibraryFROMGY+draw.
CanonicalcardotherETBmodalfullysupported. Needexactcostnewobjectlink+native
selfGYbinding; current scripts.definitions onlymodes0/1/2 noactivation3. Inspect
costparser andbodyseparately; likelysource-selfshufflewordorderunsupported.
Keepgoingallcards, no commits/push/deploy, preservetree.

## TWELFTH VERIFIED / CONTINUE LOCAL WORK

Inventory58951 CLOSED0 `/tmp/fyodor-twelfth-card-rules-inventory.json` confirms
**27922FULL/4146PARTIAL**, commanders2968/3502. Exactly EarthbenderAscension+
GlimpseImpossible promotions, ZERO FULLloss vs11th. Final11canonicalEarthbender
tests20373 CLOSED0 `/tmp/fyodor-reflexive-counter-final.log` (earlierexpanded50419
closed1 solelyETBtesttargetedcastinstead oftrigger, fixedtochooseactualETBtarget).
Reflexiverelated191PASS37024CLOSED0; priorGlimpserelated143PASS38072CLOSED0;
Glimpse15focusPASS5976CLOSED0. Finalmypy96741CLOSED0 422filesPASS, fullapp+newtests
RuffPASS/diffPASS. No liveparent audit sessions remain. Sourcefreeze RELEASED.
Need nofullsuite. Lastcore85PASS11th, frontend unchanged92tests/buildpriorpass.
User demandskeepgoingALLcards. Sixagentsallhitusagelimit, parentcontinues solo.
Next root read-only MultiversalPassage: chosen.choice_head/_enters_choices currently
onlysupports choose-type-plus-entercounters line, needjointchoice+pay2life entry
replacement +305.7 selfsetchosenlandtype. Don'tdelete tracked/untrackedwork.

## TWELFTH SOURCE FREEZE — LOCAL TWO-CARD BATCH

Last verified ELEVENTH 27920FULL/4148PARTIAL commanders2968/3502, seven exact
promotions/zeroFULLloss, `/tmp/fyodor-eleventh-parallel-card-rules-inventory.json`.
Agents hit platform usage limits (all six), parent continuing solo. User explicitly
requires allcards done, do not finish atcheckpoint. No commits/push/deploy.

TWELFTH active inventory58951 `/tmp/fyodor-twelfth-card-rules-inventory.json` +log,
-j2, app sources FROZEN until inventory complete. Two scopes:
- GlimpseImpossible native-only parser `exile_spawn_cleanup.py`, earlyscripts hook.
  exiletop3 exactrefs, normaleotplaygrant, native delayednextANYendstep with
  interveningif live_ref_count>0 attrigger+resolution, returnGY actual-outcome
  ref_count forSpawncreation. No primitive/registry added. Fix native general
  scripts.rename_bindings to namespace live_ref_count, and triggers._add to use
  initial bind_refs while checking delayedinterveningif (resolutionbindsalready).
  15 canonical focus PASS `/tmp/fyodor-glimpse-expanded-fixed.log` (session5976
  closed0). Related143 PASS `/tmp/fyodor-glimpse-related.log` session38072closed0
  (delayed,23b,33a,35b,Dragonhawk13,blockcold2). Canonical10fixture. CoverageFULL.
  Empty/fewerthan3, sourceexile, actualpaidBolt/land, noSurvivornoTrigger,
  lastBoltcastinresponse0spawn, RIP/LeylineactualGY0, DS6, Cutpurse3ownedp2,
  exactoldOID rejection, opponentend/currentend→nextplayerend, allSpawnactualC
  sacabilities verified replay/JSON.
- EarthbenderAscension generic boundedreflexivecounter-interveningif support in
  scripts._reflexive: only immediatelypreceding add_counters who=self and parsed
  leadingcondition onselfcounters, pinantecedentself instead of originalland event,
  ability.if gatestrigger +only_if skipWHOLEabilityatresolve (bothcounterANDtrample).
  Canonical9fixture/test_rules_reflexive_counter_threshold.py. First8PASS exit0
  `/tmp/fyodor-reflexive-counter-fixed.log`, session42747 needsclose; expanded11
  session50419 RUNNING log`/tmp/fyodor-reflexive-counter-expanded.log` covers source
  blinkLKI/DSmultiplecounterreflexives+actualETBearthbend/search inadditionto first8.
  Counterprevention/Solemnity, belowthreshold,4+, realHexmage response removingall
  counters and stoppingboth effects alreadypassed. InitialHexmageability0 first
  strike was testtypo fixedbyfindingactualactivatedindex. CoverageFULL.

Central mypy96741 log`/tmp/fyodor-twelfth-card-rules-mypy.log` 422filesPASS (needs
sessionclose). FirstGlimpse mypy46593closed1 fixedtwoannotations only, do notclaim
thatpassed. Newreflexiveregessions37024 RUNNING fivemodules log
`/tmp/fyodor-twelfth-reflexive-regressions.log`, >190dots nofailurecurrently. New
focused11test50419 RUNNING. Allapp+3newtestsRuffPASS,diffcheckPASS. Eleventhinitial
Ruff log had blockcoldfixtureimportF811/sorting; fixed by localfixturewrapper and
explicitrerunRuffPASS (don'trepeatoldlog'sincorrectPASSclaim). Coldblock2already
reruninside143relatedpassed afterfixturewrapperfix.

Onboarding skill NOW available cloudc0/setup readplusonboardingreference. Existing
saved install_script/start_skill already complete (readconfig showedpublished
baseversion/no draft), no newsetupconfig needed. CurrentpipcheckPASS. Setup does
notblockauthorizedcoding. Keep existingcheckout; no newworktrees.

Next readonly candidates: Glimpse nowimplemented. Root Powerbalance canonicalraw
and rulings `/tmp/fyodor-powerbalance-{oracle,rulings}.json`. IMPORTANT Oracle says
compare RESULTING SPELLmana value, not revealedcard! Ruling explicitly allows
prototypeFrogmyr7→prototype4 whenopponentspellMV4. Native free_cast mv_eq supports
exactequality but cast_free currently rejects a.prototype, needgenericcost/choice
interface forprototype beforemarkingFULL. Do notusecardMVonlyshortcut. Armored
Skyhunter fixture `/tmp/fyodor-armored-skyhunter-cards.json` ready, previousagent
plan incomplete; optionalEquipmentattach anycontrolledcreature vsmandatoryAura
host, actualpostentrycharacteristics, randomexactrestbottom.

## TENTH VERIFIED; ELEVENTH IMPLEMENTATION RELEASED

ELEVENTH VERIFIED: inventory2972 CLOSED0 `/tmp/fyodor-eleventh-parallel-card-rules-inventory.json`
**27920 FULL/4148 PARTIAL**, commanders2968/3502. Exactly seven promotions:
Urabrask//GreatWork, LastAgniKai, OneWithMultiverse, Stormdrake, ArchangelTithes,
DescendantsPath, Dragonhawk; ZERO FULL losses. Combat10011 CLOSED0 137PASS.
All central checks above PASS (129focus+2coldblock+85core+137combat); types421PASS,
Ruff/diffPASS. Freeze released for next local work; agents hit usage limits.

ELEVENTH SOURCE FREEZE / central verification (latest): all seven app scopes are
stable, including Urabrask10 canonical PASS and OneWith22 PASS. Agents then hit
platform usage limits; do not assume they can continue/restart. Parent continues
independently. Inventory2972 running `...eleventh-parallel-card-rules-inventory`
(.json output/.log), -j2. Final mypy48835 CLOSED0 421filesPASS; remainingfocus85457
CLOSED0 50PASS (GreatWork10/Archangel18/OneWith22). Stablefocus27465 CLOSED0 79PASS
(fournewcards76 +priorcoldpayment3); core39173 CLOSED0 85PASS. Fresh-process
blocktax2PASS session92600 CLOSED0, new test_rules_block_tax_cold_load.py covers
both manual pending paid_then and paused mana rider, imports production engine
only in child, checks real blockcommit/spending/replay/JSON. Fullapp+8newmodules
RuffPASS; diffcheckPASS. Combat regressions10011 RUNNING six modules, log
`/tmp/fyodor-eleventh-combat-regressions.log`. Read setupskill nowavailable:
cloud c0/setup +onboardingreference; existing saved install/start configuration
already contains full tested workflow, no replacementneeded. pipcheckPASS.
No nextbatch appchanges until inventory ends. Readonly Glimpse prep ready in
`/tmp/glimpse-impossible-plan.md`, canonical9 fixture+scaffold; native-only parse
candidate. Root next Powerbalance fetched /tmp/fyodor-powerbalance-oracle.json;
likely may_rest/look_top reveal+exactrefs/only_if eventMV==refMV/free_cast native
without imposing equality onchosen spellface. ArmoredSkyhunter canonical20
fixture exists /tmp/fyodor-armored-skyhunter-cards.json; no finished plan yet.

ELEVENTH live update (2026-10-20): explicit user authorization for subagents;
six agents active. Carpet Dragonhawk13 focus+111 related verified; temur
DescendantsPath21 focus+52 related verified; steel Stormdrake26+108 verified;
counter Agni16+157 verified. All four imported scopes stable. Counter now owns
ROOT Urabrask completion: initial zone_owner/GRANT_ZONE/dynamic grant matcher and
choice_key=p.id already landed, canonical/gameplay verification underway. Flash
OneWith and palantir Archangel still completing tests. Parent preliminary mypy
421files PASS exit0 (session95449 closed), fullappRuff PASS; final audit must rerun
after all source stable. Parent core session39173, log
`/tmp/fyodor-eleventh-parallel-card-rules-core.log`, running; stable-four plus
coldpayment focus session27465, `/tmp/fyodor-eleventh-stable-focus.log`, running.
No eleventh inventory yet. Next READONLY reservations: carpet GlimpseImpossible,
temur ArmoredSkyhunter; steel choosing next. No app edits for next batch until
central sourcefreeze/audit released.

FINAL tenth `/tmp/fyodor-tenth-parallel-card-rules-inventory-final.json`:
**27,913 FULL /4,155 PARTIAL**, commanders **2,966 /3,502**. NINEpromotions,
ZERO FULLloss vsninth; exact7expected+InsideInformation+UnluckyWitness (11new
canonicalcollateralPASS). Finalinventory27537 closedexit0, mypy83732 closedexit0
**417filesPASS**, fullapp+newfocusRuffPASS,diffcheckPASS. Originalinventory63218,
focus90702 **184PASS**,core80877 **85PASS** allclosedexit0. Mypy8883 exit1only
noredeflocalresumeannotation; counterremoved2ndannotation, finaltypesPASS no
behaviorchange. No unclosedparenttenth sessions remain. Collateral11PASS log
`/tmp/fyodor-life-limited-collateral.log`, test_rules_life_and_limited_exile_collateral.py.

UserrequireskeepgoinguntilALLcardsdone; explicitlyauthorizedsubagents. Parent
releasing ELEVENTH now, noinventorywhileimportedsourceactivelyediting. No commit/
push/deploy. Preserveallpreexisting/uncommittedwork. All testcommands backendvenv,
full inventory-j2,parentcentralizesmypy,agentspytestserial/-n2max.

ELEVENTH assignments/readonlyartifactsready:
- ROOT Urabrask//GreatWork finalSaga chapterIII: untilEOTmaycastinstant/sorceryfrom
  ANYGY (includingfuturearrivals), ifcastthiswaywouldGYexileinstead, exileSaga/
  returnfront. GRANT_ZONEpermissions regex currentlyyourGYonly; dynamicgrant_play
  alreadyexists butownerbound. Neednative allownergraveyard Permission flag+zone
  match, propercast-linkedexile rider, retainpermissions throughsourceblink. Root
  willcoordinatepermissions.py withflash (heownsdifferentstaticONCE_FREE/grants
  choice/hints). NO root11app edits yet. PriortenthrootEladamri14+149=163PASS.
- flash OneWithMultiverse readonlyplan: addstaticONCE_FREE handORlibrarytop zones,
  sharedsourceOID:abilityindex once_key. Moreimportant distinguishablefreegrant
  choices: unlimited Citadel lifeMVgrant currentlymasks limitedtruefreegrant and
  free_castable examinesdefaultgrantonly; mustofferindependentpermissions/costs,
  preserveusecap/counteredcasts/sourceblink. No codeyet.
- counter LastAgniKai `/tmp/last_agni_kai_cards.json`; plan filterednativefight
  excessbinding onlyopponenttargetOID, redmanaactualexcess, timedunspentcolor
  retention ALLexistingANDfuture R throughEOT, notonlynewlygeneratedbatch.
  Nativefightbind_excesscurrently sums BOTHrecipients; narrowrecipientfilter.
  Generic this_way.excess limitsplain1targetdamage; newboundedleafplanned.
- palantir ArchangelTithes `/tmp/archangel-tithes-plan.md`,
  `/tmp/archangel_tithes_cards.json`17cards. Blockingdeclarationtax uniqueobjects,
  typedpostpaymentcommit,CPS/cancel,sourceattackingcondition,playermultiplayer,
  mustblockneverforcesNEWcost butalready-paidmultiblocker mayneedfreeassignment.
  Coordinatecounterifcastingpay_mana hooksrequired; DeclareBlockers.sources missing.
- carpet Dragonhawk `/tmp/dragonhawk-plan.md`, `/tmp/dragonhawk_cards.json`,
  `/tmp/test_rules_dragonhawk_draft.py`. Nativeexile_top+binding/grantnext_end_step/
  delayed.create_plain; missingexactstill-exiledrefcount multiplier2eachopponent,
  preserveonedamagebatch,sourceindependent andstep_serialnextownendexpiry.
- temur DescendantsPath `/tmp/fyodor-descendants-path-plan.md`,20cardfixture
  `/tmp/fyodor-descendants-path-cards.json`,11draft
  `/tmp/test_rules_descendants_path_draft.py`syntaxRuffonly. Revealcurrenttop/
  checkderivedOFFBFcreature/typevsBFCreaturesonce (Grist/changeling/Maskwood),
  castnativegranted_casts.ask decline=ripple withNOcreaturespellfilter: qualified
  creatureCARD cancastlegalnoncreatureMDFC/Adventureface. Exactoriginalrefbottom
  ifnotcast inclillegal/cancel, beforelaterresponses. No newtrigger/castinghooks.
- steel VolatileStormdrake readonlyplan exacthexproofactivated+triggeredabilities
  (noindividualsubkinds), nativeexchange+energy/optional sacrificeconditiongate.
  targets.source_of currently tagsONLYspell=True, Characteristics ALSOhasis_ability;
  explicitmutuallyexclusiveflagproposal evenactualsourceitselfisspell(Ulamog
  casttrigger); audit as_spell clearsabilitytoo. Known source=Nonemanualedge.
  Nativeexchange successcompareexactOIDs/controllers thenEEEE+unlesspayMVenergy,
  sacrificeonlyifstillcontrolled. No codeyet.

## TENTH SOURCE FREEZE — central audit RUNNING

All seven scopes implemented/stable; parentfreezeACTIVE. Do not edit imported
app files untilinventory ends. Userauthorized6subagents; keepgoingaftercheckpoint,
NO commits/push/deploy; preservehugeexistingtree. LastVERIFIEDninth27904FULL/4164
PARTIAL, commanders2964/3502. TenthcountNOTyetverified.

Centralsessions (poll write_stdin/checkEXIT):
- inventory63218, `/tmp/fyodor-tenth-parallel-card-rules-inventory.json`, logstem.log,
  `python -m tools.inventory --db ../data/cards.sqlite --out ... -j 2`.
- mypy8883, `/tmp/fyodor-tenth-parallel-card-rules-mypy.log`: one counter-owned
  newcasting1652 'resume alreadydefined1631'[no-redef],417files. Counterprepared
  annotationonlyfix butHOLDduringinventory; rootnotifyafterinventory andreruntypes.
- core80877, `/tmp/fyodor-tenth-parallel-card-rules-core.log`, same85protocolprivacy/
  decisions/collections/history/offlinedeck/save/reviewcore selection.
- centralfocus90702, `/tmp/fyodor-tenth-parallel-card-rules-focus.log`, -n2 nine
  modules: turntimber,reveal_hand_or_top,choreographed_sparks,colored_amount_payments,
  nashi_life_permissions,ainok_strike_leader,sunforger,mana_rider_continuations,
  payment_cold_load. Expected~184 new+paymenttests; actualcountafterfinish.
- appRuffPASS exit0 `/tmp/fyodor-tenth-parallel-card-rules-ruff.log`. DiffcheckPASS.
  Activeearlier diagnosticmypy417PASS beforecounter'slastrequiredpaymenthook,
  session96795closed0; finalcentralerroraboveauthoritative.

Verified owner tests beforecentral audit:
- ROOT Eladamri **14 new +149 related=163PASS exit0**
  `/tmp/fyodor-reveal-hand-or-top-regressions.log`, session95427closed0. First13
  focusPASS `/tmp/fyodor-reveal-hand-or-top-final-focused.log`, session95221closed0.
  New leaf `app/rules/reveal_hand_or_top.py`; scripts.parse_effects exact2sentence
  hook; effectsPRIMITIVES/RESUME eagerregistration. Private 'top' option noID/name,
  serverexactref, native reveal then _return_cards under='you'. Costs+yourturn
  gate reused. SourceSwordsdeparture privatechoice,hand/topcreature/noncreature,
  emptyzones,sourcecan'ttap twice,Priest/Cage, andGristderivedcreaturecard→PW3loyalty.
  Canonicalfixture `reveal_hand_or_top_cards.json`, testmodulematchingname,
  docs/research/reveal-hand-or-top.md. One test initially KeyError hidden card
  absent fromview; fixedassert actualcardIDnotinprivatecards (correctprivacy).
- carpet Turntimber **14focus/132combined PASS**, nativepick conditionalentry
  counter selector, new scriptsrider only. BothMDFCfaces, DS/Solemnity/Priest/Cage,
  Ballista,exact7looktail,ChupacabraETB. No furtherappchanges.
- steel ChoreographedSparks **17+47=64PASS**, noncopiablelayer6copy_gain grants
  survivecopiedspell→token400.7a; Clone doesn'tinherit. OrdinaryRECURRINGendstep
  sacrificeability (notnext-onlydelayed),Staffeachcopy,ParallelLivesnotdoubling
  resolvingcopyspell,hasteattack,X/modes,sourcecontrol/departure/Stifle/DressDown.
- counter LeylineTyrant **17+133=150PASS**, typed NUMBER input+pass foranyamountR,
  pay0distinctdecline,73/300amounts,unaffordable999999999guardbeforeallocation,
  compactlabels avoidRulesMana.label/PaymentRecord.max200 withoutschemasweakening.
  Nativecolored_amount_payments leaf +paid_x,optional_payment amount_label, narrow
  reflexive self_gone 'it deals'→~ sourceLKI. Manual/autoMountain,Stifle,savesallpass.
- temur Ainok **24+151=175PASS**, aggregate self-or-ownedcommandertriggeronce,
  ONEtokenbatch withperrequestrecipient_ref through BOTH replacement/entrypause
  +APNAP sorting; noexclude/fakeevent. Tokencontrolleractivecheck,ReturnFavor
  offturncopiedtrigger tappednotattacking,Clonecommanderdesignation,Marneusonebatch,
  sourcecontrollerchange,departedopponent,Visitation/Cutpurse/Moonlight/Chatterfang/
  Lives/Peregrin+AdaptiveAutomatonentrychoice+JSON allpass. Scopedcoverageexemption.
- flash Nashi **28+73=101PASS**, persistedPermission.life_mv,forwarding+sharedhint/
  actualcastlifehelper,oneplaycaplandORspell,copytriggerseparategroups,faceMV/X0,
  can'tpaylife0exception,otheraltsforbidden,normalAdventurefollowon,sourceblink,
  serialexpiry. Temporary ordinarycastNone-merge stagingbug fixedimmediately;
  allfinaltestspass. No callbacks/CPSmodification; nofurtherappchanges.
- palantir Sunforger **26+81=107PASS**, self-UNATTACHcost useslegalactualhost,
  searchboundcardlibrary→requiredcast→shuffleaftercast, cardqualifier NOTreapplied
  tosplitcastface(Fire/Ice blueIceallowed),Agent/Cage/copies,mandatoryprivatecosts
  118.8c and exactmana payment118.3c. Countercastinghook: requirednonfree lockedcost
  ifpoolshort ->nativepay_mana manualwindow withdeclineactivatingmana flag; ifpool
  covers mustpay sources=[] andcast; normalmode/targetcancel stillreoffers.
  Thorn+unusedMountain decline/noactivation,pooledC1mandatory,Fling,Burstkicker,
  X0,LightningAxe paid/decline,emptyhandThrill,qualifiedSurgeOfStrengthmaydecline,
  true NEW PROCESS savedrequiredpay_mana resume allpass. Counter44CPS/coldPASS.

Next steps: finishcentral audit, compare againstninth forFULLloss/promotions;
validateanyunexpectedcollaterals withcanonicaltests. Fixonlyannotationerrorafter
inventory ends, rerunmypy+Ruff. Updateverifiedcheckpoint andCONTINUEeleventhbatch,
notendturn. Allagentsidle/sourcefrozen now; followup_task torestartthem. No new
11thassignmentsyet. CandidatefirstPARTIALs includeUrabraskGreatWork,LastAgniKai,
OneWithMultiverse,VolatileStormdrake,Akiri,ArchangelTithes,DescendantsPath,
Dragonhawk,Eladamri nowdone etc. Prior sourceplans/research notes below preserved.

## TENTH BATCH ACTIVE — ninth checkpoint VERIFIED, freeze RELEASED

Final authoritative inventory AFTER all fixes/bootstrap:
`/tmp/fyodor-ninth-parallel-card-rules-inventory-verified.json`
**27,904 FULL / 4,164 PARTIAL**, commanders **2,964 / 3,502**.15promotions,
ZERO FULLloss against eighth. Session74957 closedexit0. Finalmypy415PASS,
session7283 closed0; fullappRuff+focusedhelpersPASS; diffcheckPASS. Ninthcentral
235focusPASS +87finalpaymentPASS(overlap) +85coreprivacy/offlinePASS. Counter41
focus+3realcoldprocessresumePASS plus267+53relatedPASS (overlapfocus).

ALL SIX children explicitly RELEASED / assigned TENTH implementation:
carpet Turntimber; palantir Sunforger; temur Ainok; flash Nashi; counter Leyline
Tyrant; steel ChoreographedSparks. ROOT Eladamri hand-or-top reveal/creature-entry
leaf. App sources activelyediting: NO inventory untilnextcoordinatedfreeze.
Do not stop/endturn aftercheckpoint: user says keepgoinguntilallpartialdone.
No commit/push/deploy. Preserve largepreexistinguncommittedtree.

Root moved five wronglynested docs from backend/docs/research into root docs/research:
intuition,see-double-collateral-validation,display-of-power,external-payment-
continuations,destroy-type-reveal. Older backend/docs artifacts leftpreserved.

## Ninth final audit ACTIVE after cold-load bootstrap fix

All imported app sources FROZEN. Latest authoritative work-in-progress:
- Last initial ninth inventories BOTH **27,904 FULL / 4,164 PARTIAL**,15promotions,
  zeroFULLloss versus eighth; commanders2964/3502. Both inventory sessions closed0.
- AFTER reserved-life fix: root payment **87 PASS exit0**
  `/tmp/fyodor-ninth-parallel-card-rules-payment-final-verified.log`, session28100
  closed0. Earlier invalid guard selector run exited5/no tests; corrected run is
  authoritative. Root original18-module focus235PASS (before last pc fixes).
- Counter **41 own focus PASS**, plus prior267+53 regressions PASS. Three actual
  **NEW PROCESS save/load/resume** cases PASS (`tests/test_rules_payment_cold_load.py`,
  `/tmp/fyodor-cps-cold-load.log`): RiftBolt suspend, Curator cycling, Nihil paid
  trigger; child imports productionengine only, NO testhelper/injection.
- Root fixed lazy special stage registration by eager `_special_payment_tails`
  import in engine.py afterapp.rules group (casting initialized). No other missing
  cold handlers. Root/counter both verified fresh import. This is LAST app change.
- Final AFTER-bootstrap inventory **session74957 RUNNING**, output
  `/tmp/fyodor-ninth-parallel-card-rules-inventory-verified.json`, log same stem.log;
  MUST poll write_stdin and checkexit, comparecounts/promotions/noFULLloss.
- Final AFTER-bootstrap mypy **session7283 RUNNING**, log
  `/tmp/fyodor-ninth-parallel-card-rules-mypy-verified.log`; mustpoll/exitcheck.
  Prior finalmypy415PASS closed0. Ruff fullapp+counterfocus+rootattack+helperPASS
  aftercounterfixedtest-onlyI001 imports. Root gitdiffcheck PASS.
- Core/privacy/history/save/offline85PASS exit0 alreadyverified thisbatch.

Once verifiedinventory+mypy end0, update checkpoint docs, release team+plan and
**CONTINUE TENTH batch**, don't endturn. User expresslyauthorized subagents.
No commits/push/deploy. No app edits while current inventory runs.

Next prepared TENTH ownership (all READ-ONLY until rootexplicitrelease):
- carpet Turntimber as below; palantir Sunforger as below; temur Ainok as below;
  flash Nashi as below; steel ready nextcopyfamily ChoreographedSparks (notyet
  assignednextscope; currentPARTIAL evenDisplay/SeeDoubleFULL; mode2needs copy
  creature spell gains haste+delayed token sacrifice).
- counter LeylineTyrant newlyassignedread-only prep: nativepaid_xtimes min1/max40
  wrongforanyamountR (maypay0, mustallow>40). Existing frontendNumberChoice /
  backendgroup_choice.NUMBER viaChoose.name supports typednonnegative+pass; reuse
  withmanaaffordability guard before constructinglarge costs. Prepare/tmp only.
- ROOT EladamriKorvecdal: `/tmp/fyodor-eladamri-oracle.json`, canonical extracted
  `/tmp/fyodor-eladamri-cards.json` (onlyEladamri sofar). Missingactivated ability:
  G,T,tap2otheruntappedcreatures; revealcardfromhand OR topcardlibrary; ifcreature
  putBF; yourturnonly. Cost/gates alreadynative. Newprivatechoice leaf likely
  easiest. Options handcards + synthetic' top'option withNO card_id/name so source
  removal doesn'tleak hiddenlibraryidentity; serverresume holds exactref. Selection
  reveals thennative conditionalreturn/attachments.entry, preservingcounter/Aura/
  Priest choices. Hand/libraryempty resolvesnothing; noncreatureonlyreveals. Source
  mayleave/controllerchange whileabilitypending; activatorfixed. Look-top static
  currentlynative but no longerallowslook aftersourceleft. No rootapp edits yet.

## Ninth validation nearly complete — one reserved-life context fix pending

Initial ninth inventory `/tmp/fyodor-ninth-parallel-card-rules-inventory.json`
**27,904 FULL / 4,164 PARTIAL**, commanders **2,964 / 3,502**, 15 promotions,
ZERO FULL losses versus eighth. All expected promotions, including See Double
collateral with11 canonical tests. Inventory session57866 closed exit0.
Central18 focus modules **235 PASS exit0**, session77874 closed; log
`/tmp/fyodor-ninth-parallel-card-rules-focus.log`. Core/privacy/history/save/offline
library **85 PASS exit0**, session29107 closed. Mypy **415 files PASS exit0**,
session54921 closed. Ruff app+18 focus+injection helpers PASS. Diffcheck PASS.

**Not final checkpoint yet:** counter found pc._resume always restoring an
already-equal actor/reserved-life context can undo a handler's reserved-life
cleanup. Only counter is authorized this exact app fix now; meaningful regression
being prepared. All other source frozen. After fix+tests, rerun FINAL inventory
(source consistency), mypy and relevant payment checks, then release next batch.
Do not simply stop/end after checkpoint; user explicitly says keep going.

Ninth promotions: The Aetherspark; Abundance; Wild Magic Surge; Intuition;
Ruthless Technomancer; Semblance Anvil; Deep Gnome Terramancer; Urza's Workshop;
Neoform; Nine-Lives Familiar; Paradox Haze; See Double; Display of Power;
Obeka, Splitter of Seconds; The Ninth Doctor.

Counter final related **267 PASS +53 legacy Sphere/review28b PASS** distinct;
actual Sphere/all five Eggs ordinary stack abilities correct under605.1a, all six
retain FULL. All low-level injected-rider tests use legal printed source text;
shared opt-in helper prepends internal structured draw metadata below classifier.
Flash special/optional/external27 injection cases PASS; architecture counter guard
PASS after native suspend pipeline and obsolete exception removal.

Next READ-ONLY prep artifacts (no app edits before release):
- carpet Turntimber: `/tmp/turntimber-symbiosis-plan.md`, fixture
  `/tmp/turntimber_symbiosis_cards.json`, draft
  `/tmp/test_rules_turntimber_symbiosis_draft.py`; native pick conditionalentrycounter
  needs small _picked gate+scripts rider. Ballista/Cage/entryreplacement edges.
- palantir Sunforger: `/tmp/sunforger-implementation-plan.md`,
  `/tmp/sunforger_cards.json`, rulingsJSON. Native self-UNATTACH unsupported,
  mandatory found-card cast flag+native library cast then shuffle; don'treapply
  cardqualifier to split castface (Fire//Ice blueIceallowed).
- temur Ainok: `/tmp/fyodor-ainok-plan.md`,
  `/tmp/fyodor-ainok-strike-leader-cards.json`,
  `/tmp/test_rules_ainok_strike_leader_draft.py`. Requires aggregate attackerunion
  once; native create_token_batch explicit recipient_ref request lineage preserved
  through BOTH replacement and entrychoice pauses. Existing create_attacking_each
  unsafely ignores False and uses carddiff; do NOT just lift coverage refusal.
- flash Nashi read-only prep requested (one shared play permission cap incllands,
  altcost life=MV; no code yet).
- root researching Leyline Tyrant anyamountR reflexive; no app edits. Native
  paid_x times currently min1/max40, but Tyrant must allowpay0 and anypayableamount;
  don'tnormalize into times blindly or cap legitimatechoices.

## Verified eighth checkpoint; ninth implementation active

Latest VERIFIED inventory: **27,889 FULL / 4,179 PARTIAL**, commanders
**2,962 / 3,502**. Seventeen promotions and zero FULL losses versus seventh.
Authoritative inventory: `/tmp/fyodor-eighth-parallel-card-rules-inventory-final.json`
(exit 0). Central mechanic checks: 194 verified cases; core/privacy/offline
library checks: 85 PASS; collateral checks: 20 unique PASS. Mypy: 410 files PASS.
Ruff and diff checks passed. All eighth sessions closed.

Ninth batch is actively editing app code: do not run inventory until coordinated
freeze. Counter owns casting/payment continuation foundation and internal callers;
root owns combat attack-tax terminal; steel owns assist/licids/rooms; flash owns
optional_payment propagation and Abundance ordinary replacement (109 PASS).
Temur owns Paradox Haze/Obeka/Ninth Doctor, carpet owns Nine-Lives Familiar,
palantir owns The Aetherspark and lethal-host event-time trigger capture.
Intuition is stable with 72 PASS. Root Ruthless Technomancer minimum nonmana X
is implemented with 9 focus PASS; related cost/combat validation running.
No commits, push, or deploy. Preserve all existing changes.

Ninth progress: root Ruthless minimum-X **10 focus PASS** (11 including corrected
legacy Simian mana-provenance assertion); root attack-tax terminal **2 PASS**
through synthetic mana-draw source and actual Abundance, accept/decline with
save/replay before declaration. Generic cost/banding batch149 initially146PASS
with two manual-source regressions subsequently fixed/verified by counter and
one old raw mana assertion corrected precisely. Root Neoform search instruction
entry counters **6 focus PASS**: exact sacrificed MV+1, fail-to-find, Doubling
Season, Solemnity, Priest exile; related native tutor regressions running.
Steel Assist/Licid/Room CPS **49 unique PASS**. Flash optional CPS **112 unique
PASS** (40focus +72tap-X/sized/deferred), canonical Sphere/Egg now instant-only,
so explicit synthetic mana-draw fixtures test legal generic CPS boundaries;
do not remove actual timing restrictions. NineLives17focusPASS. Aetherspark17
focusPASS. Temur upkeep13+72+107PASS; final17 after casting import window.
Additional parallel scopes active: carpet Urza's Workshop selector vocabulary;
palantir Semblance Anvil linked type reductions; steel Wild Magic Surge;
temur Deep Gnome Terramancer not-played entry events. Counter casting CPS still
active, flash coordinating disjoint special-action tail ownership. No freeze yet.

Later ninth progress / important correction: **85 core/privacy/offline-library
checks PASS exit0** `/tmp/fyodor-ninth-parallel-card-rules-core.log`. Root Neoform
77 native tutor regressions PASS. Root injected attack-tail2 cases PASS, rerun
with shared helper pending central batch. All ordinary card scopes frozen except
steel Display of Power and counter classification/CPS. Semblance13+111 cost
checks; Aetherspark17+139 related checks passed, one architecture guard from
new suspend tail routed to flash. DeepGnome13+118 PASS; upkeep17+72+107 PASS;
NineLives17within189PASS; Workshop11+162 unique related verified (two old raw
mana assertions precisely migrated to mana_pool). WildMagic15+52related PASS.

**Pinned CR605.1a correction:** a mana ability cannot move cards to/from a library
in its own cost/effect, ignoring replacement effects. Thus canonical Sphere/Egg
abilities are ORDINARY activated abilities (their instant-only reminder is not
permission to activate during payment). Counter owns precise oracle.py correction
and actual stack/response tests. Earlier synthetic Addmana.Drawcard fixtures
likewise cannot prove legal mana classification. Flash created opt-in shared
`tests/payment_rider_injection.py`: synthetic printed sources have legal mana text,
then tests inject structured draw riders below classifier ONLY to test generic
persistent continuation boundaries. Root attack tests migrated to helper; flash
migrates optional/special/external tests. Preserve CPS foundation: genuine future
replacement of mana-ability life gain by draws can require it, but do not claim
illegal direct draw-mana Oracle automation. Update docs to remove old assumption.
Counter also fixes automatic sources to resolve each source/rider before later
sources tap or final mana is spent. Central diagnostic mypy415files found only
counter-owned two casting typing errors, being corrected. No inventory until
all imported source frozen. UPDATE: all card/parser scopes now frozen, including
Display of Power13canonical+31relatedPASS; only counter's CPS/classification final
checks remain. Flash optional/special/external27 injected cases PASS; architecture
counter guard PASS after suspend routes via native pipeline and obsolete suspend
exception removed. Root attack2cases migrated shared injection helper, needs
central rerun. Core85PASS exit0. Do not start new scopes until checkpoint release. Last VERIFIED remains eighth **27,889 FULL /
4,179 PARTIAL** (the explicit numbers are authoritative; no ninth count yet).



### Previous eighth work-in-progress notes (superseded by verification above)

## Active eighth batch — almost stable, no eighth inventory yet

Latest VERIFIED coverage remains seventh **27,872 FULL /4,196 PARTIAL**. No newer
coverage claims. All eighth scopes frozen except palantir's explicitly approved
continuation fixing borrowed modal/selfcontained/true-linked abilities; wait for
its canonical+related tests before central eighth freeze/inventory.

Eighth completed (no further imported edits pending):
- ROOT Grist **18 canonical focus**, current combined **74 PASS exit0**
  `/tmp/fyodor-grist-final-history-regressions.log` (session62129 may need final
  poll); prior **195 native commander/tutor/layer/entry/hidden PASS exit0**
  `/tmp/fyodor-outside-battlefield-self-regressions.log` session3562 closed0.
  Grist moduleoutside_battlefield_self exact parser/static; layers4+7b from
  layer1, prospective chars.as_cast intrinsic types/PT for creature-restricted
  payment. Commander eligibility now correctlyincludesGrist => next inventory
  commander denominator shouldincrease3501→3502. Shared _search_matches uses
  current Plan.ch (cached once per card) instead ofrawprinted; Maskwood depends
  on selfCreatureaddition andnowworks. FaceDownEXILE derivedreturnsnochars406.3a
  while rawprinted/prospectivecasting stays separate. ActualDoubleMajor enters
  tokenPWloyalty3, Reanimate/GreenSun, CastleGarenbrig restrictedunits, actual
  commandercast andPriest/Moonlightfuture-entry allpass.
  Found/fixed `_zone_facts` earlyBFentryreturn dropped leave_graveyard event;
  now collects beforeentrybranch, existinglookbacksourceintervals preserved.
  ActualSyrKonrad seesGristenterGY/leaveGY, reanimatedKonraddoesNOTseeownleave.
  Native _card_in+historyintrinsiccardqueries applynonBFselfeffects. Mypyroot
  outside4tuplefloatannotationfixed. Ruff/diffpass. Runtimeappstable.
- temur SphinxSecondSun/Yshtola **120PASS** (16new+79untap/phase/delayed/duration
  +25combatqueue). New savedstepchronology supports all delayedconstructors,
  extra same-turn untap reusesproperchoices/stun/phasing/exert withoutturnreset;
  HollowTreeschoicekeepfix, OperaLoveSongnextendexpiry atsecondend, Pactnext
  upkeep same-turn extra tested. Canonical20cards. RelatedBarbedSextant rawmana
  migrated to mana_pool.
- steel WindsAbandon/Settle **142PASS** (26owned+116related). ExactN per-creature
  nativeWindssearches vs ONE Settle up-toNsearch; ObNixilis3vs1triggerproves.
  Shared _finish_search defercards permits allsearchesbefore simultaneousBFentry;
  top4sameMindcensorcardsreserved uniquely,noadvance/leak; Agent/private, Ashiok,
  tokens/animatedInkmoth/commander refund,hexproof,overload,shuffles alltested.
- carpet EmeriaShepherd17+NyleaPresence13 newfocus; **164unique selected related
  verified** (batch160pass/4rawmana legacyassertionsfixed→wholewave12d17pass).
  Earlier genericoptional/instead392PASS+3rawmanafixedexactpass. New typed
  conditional destination for fixedGYtarget/eventlandcurrentPlains-orLKI, native
  return+AuraHost. Nylea addsfivebasics without erasingoriginalabilities/types;
  actualWUBRGmana, BloodMoon timestamporder, removal/control allpass.
- counter FrayingSanity/RavenousTrap **205verified** (main204pass+one testwrong
  uniqueGYsize6vs5 corrected/exactresetcasepass). No runtimefailure; exactAura
  OID/LKI viaDisenchant/Flicker attachelsewhere, repeatentries/noTokens/copy,
  newturnreset/altcostannouncement allpass. Then FoodChain **151PASS exit0**
  `/tmp/fyodor-food-chain-provenance-final.log` (18focus+133related). Native
  EXILEcostselectable, exiled_mv_plus_one usesBF_LKIbeforecost (Clone7,FD1,
  copiedtoken7), anycoloronecolorwithcreatures-onlyrestriction, nestedpayment,
  selfexileasOpalescenceCreature, multikicker allpass. Scopedcasting pre-cost
  source OID/traits capture fixes selfexile/sacrifice mana source attribution,
  persisted throughpaidcolorchoice. AshnodselfsacactualCreatureArtifact/LKI old
  OID tested; no mana_units API/schema change. Legacywave17b mana_poolmigration.
- flash Commandeer/Aethersnatch/InvertPolarity **108PASS** finalselected (26new
  +mutate/review/stack) +58controlselected earlier(overlap). Correct controller
  syncforstackcard+StackEntry, permanentAura transienttargetadapter(nofakeentry),
  owner-boundmutate targets/merged controller, bothcoinoutcomes, altbluecost,
  X/kicker/casthistory. New RulesState.control_baselines exactOID retains actual
  entrycontroller onlater temporarytheftinstead ofowner; oldsavefallbackowner,
  phasekeepsbaseline/newOIDprunes. ActualstolenOrnithopterActTreason andstolen
  AuraZealousConscripts restore correctly. Ruff/diffpass.
- palantir Drana initial **95borrowing+82costrelatedPASS**, extracollision/cycle/
 1500node/facedown+ParadiseMantle/cancel testsalsoPASS. Ordinary AbilityText adds
  borrowed_origin tuple+borrowed_colorNone; safegetattrcasting foroldliveprocesses.
  Full lenderderive includesgrants/loss, iterativeSCC timestampdependencygraph,
  provenance-scoped anycolor, JSsafe deterministic newIDs withcollisionresolution
  andsafelegacydirectIDs; >32nottruncated. Phyrexian spend_as usesEXACTinternal
  W/U/B/R/G/C sentinel thenannouncedmanachoiceconvertedgeneric1; realMoltensteel
  U/life/lifeban, nochangeCactualcost/twohybrid semantics tested. Mypy3errors
  abilities_of optionalrules+iteratorvarcollision FIXEDbyowner. ONLY ACTIVE NEXT:
  borrowed modal adapter uses modal_abilities.definitions, mode memory;
  selfcontainednamedtoken/withinabilitychosenfalsemanualguards; scopedtrue607.5
  linknamespace keeps onlypairedactivationsacquiredtogether (EliteArcanist empty,
  SistersStoneDeath activatedpairnativeworks), no donorlink/choice inheritance.
  ConcreteFULLlenders Cankerbloom,KarganIntimidator,Breya,Oona,Sliversmith exposed
  realgap so ROOT requestedfinishbefore8audit, notdeferwhileclaimingFULL. Canonical
  ~7casescurrentlybeingwritten/running. Askagentstatus beforefreeze. No app edits
  byotheragentscurrently. This continuation maytouch exiled_with/selectors/X/
  copyingContext; retainactualsourceOID separatefromlinknamespace.

Early eighth mypy410 had4errors: rootoutside4floatlistfixed, palantir3fixed.
Need final central mypy onceallstable; no eighthinventoryrunyet. Frontend unchanged
since seventh; noUIchanges in8expected. Parent oldrootFOCUSfailuresessionsclosed:
97754/80789/66137/55621/67778/17226 exit1 allknownsubsequentlyfixed; hiddenfinal
51864exit0. Rootnew17Konradexact40798exit1 uncoveredBFentryearlyreturn, fixed,
then74suitepassed. Do notrerunoldfailinglogsasifnewenginebug.

NINTH PREP (research/tests only until8audited; user authorizedallnecessarywork):
- ROOT RuthlessTechnomancer: canonical nonmana_activation_x_min_cards.json +
  docsresearch nonmana-activation-x-min.md. Missingonlyscripts trailingXcan't0
  gate requires{X}mana; cost.x_chosen alreadyparsesSacrificeXartifacts andbody
  targetGYpowerX. Plannedacceptnativecost.x_chosen inminimumconstraint, native
  costs/targets/resume unchanged. Testsnotyetwritten. No ninthimportedcode.
- temur ParadoxHaze/ObekaSplitterSeconds/NinthDoctor extraupkeeps:12collectedtests,
 11canonicalcards/docsadditional-upkeep.md. CR500.10a 'youget' onotherplayerturn
  addsnothing; Obekaseparateupkeep-onlybeginningphasesaftercombat, noUNTAP/DRAW;
  Haze firstupkeep onlyeventplayer; NinthtriggerUNTAPevents thenstacksupkeep and
  addsafterCURRENTresolutionstep. Needsnewextra_stepsqueue toresumeoriginalroute.
- steel Intuition exact Gifts native search/split extension flags exactcount,
  duplicatesallowed, chosen_toHAND(restGY); actualtargetopponentbeforesearch,
  <=2library, Agent/private/searchlimits/prohibition/targetillegal. Canonical
  fixtureandtestscollected/Ruffclean, no runtimecode.
- carpet NineLivesFamiliar exacteventLKIcountercount n−1 immutable delayednative
  return/event.new OIDs, nativeentrycounterreplacements; mergedcomponentsper730.
  Docsdelayed-fewer-counters.md,9cardfixture, draft /tmp/fyodor-delayed-fewer-
  counters-test-draft.py notcollected, no code yet.
- flash Abundance canonical13cardfixture+8initialtests ready (notrun). Native
  drawbody supports optional616/APNAP/emptylibrary/sequentialdraws. Typed
  chooseLandNonland/revealuntilpredicate reuse look_top/pick_looked/rest_looked;
  one nonmatching card mustNOT usepick_lookedfallbackfoundNone→solecard. Need
  require_foundflag. NOTFULL until mana-ridercontinuationfoundation done below.
- counter dedicatedsharedpaymentCPS foundation forAbundance. ROOTauthorized
  required refactorAFTER8audit, noimportedcodeyet. Design+calleraudit
  docs/research/mana-rider-continuations.md. SerializableManaRiderFrame holdsold
  sourceOID,activator,frozenriders/index andtypedterminal. Queueviareplace.THEN
  pausesdrawbody/resumesremainingridersBEFOREcaller. Terminalstages mustcover
  priority/manual,nestedpayment, filters/autopayer andPOSTPAYcast/freecast/
  activation/assist/cycling/transmute/suspend/plot/foretell/companion/faceup/
  attack/Licid/Room/optionalpaideffects. pay_spellalreadyhelperpaidandcardmay
  alreadyonstack: DO NOTrestartoriginalintent or repay. PreservePaymentRecord+
  frozenlocals. ChromaticSphere/OdysseyEgg filterinput mustsuspendBEFOREouter
  solver/spendingcontinuation; no thennoopshortcut. Coordinateflashbody.
  Dedicatedfoundationcheckpointscope; AbundancemuststayPARTIALuntilallcallers
  supplyrealterminal. Thisisnecessaryallcardswork, no userapprovalquestion.

No commits/push/deploy, preserveallwork, CPU4RAM32 pytestserial/-n2 peragent,
parentinventory-j2/mypycentral. Do notstopaftercheckpoint; keepgoing.

## Seventh parallel checkpoint VERIFIED; eighth batch ACTIVE

**27,872 FULL / 4,196 PARTIAL**, commanders **2,958 FULL / 3,501**.
Inventory `/tmp/fyodor-seventh-parallel-card-rules-inventory.json`: **24 promotions,
ZERO FULL losses** vs sixth. Promotions: SoulStone, MindStone, GreatTrainHeist,
AvatarWrath, OjerAxonil, AncientBrassDragon, AncientBronzeDragon, FiremaneCommando,
ClaimJumper, GiftImmortality, WitnessProtection, HonestWork, MutationalAdvantage,
KarnGreatCreator, ForgeHeroes, ArcaneBombardment, LightningArmyOne, LordPain,
ContainmentPriest, HallowedMoonlight, GetawayGlamer, OneLastJob, TaleTamiyo,
NomadMythmaker. Unexpected Nomad promotion independently validated with **8 actual
canonical gameplay/replay/save tests** by carpet, exit0
`/tmp/fyodor-nomad-mythmaker-final.log`; no production edits.

Central **207 mechanics PASS exit0** `/tmp/fyodor-seventh-parallel-card-rules-combined.log`.
Core/privacy/save/history/offline-library/collection/review **85 verified**: original
run84PASS/1stale raw `.mana` storage assertion in ManaDrain save test, corrected to
`tests.game_helpers.mana_pool` preserving expected C2; exact case PASS exit0
`/tmp/fyodor-seventh-parallel-card-rules-core-mana.log`. No fullsuite.
Mypy **406files PASS exit0** `/tmp/fyodor-seventh-parallel-card-rules-mypy-complete.log`;
Ruff allapp+rootscopedtests and gitdiffcheck PASS. Frontend unchanged since sixth
92tests+buildPASS; no new UI needed for paid-copy alternatives.
Inventory was restarted after a narrowly guarded named-description parser edit:
old session37922 intentionally terminated143; FINAL session87791 exit0. Finalmypy
69078 exit0; centralmechanics71248 exit0; core16206 exit1 acknowledged/corrected;
exactfix53537 exit0. Parent source-mana rerun10123 **46PASS exit0**.

Seventh completed details:
- Lightning12focus+127related=139PASS; timed replacement survives source/control/
  originalcontroller concession until skipped nextseat expiry. Lord11+184=195PASS.
- Firemane9+135=144PASS: TriggerEvent.attacked_players declaration-time direct
  defenders; explicit other-player means nonself (not opponent alias); PW/battle
  attacks don't count as attacking player. Allhistory frozen at declaration.
- Claim14+56=70PASS: native optional searches with live opponentland recheck,
  at most two rounds, exactlyone final shuffle if searched. Failedfind counts,
  decline/no-searchprohibited doesn't; interveningif extracted normally.
- Gift15focus+203related=218PASS: sourceAura exactGY OID captured from its zone
  changeevent beforeclear; immediate native return then exacthostBF refs delayed.
  Actual mutated host returns allcomponents, Auraowner chooses legal surviving
  host under303.4d. Never attach to a later incarnation/sourceAura reentry.
- NamedAuras10focus incllegend and136selectedPASS. Real new layer3 name changes;
  notcopiable, normal color/type/ability/basePT ordering. Terminalname extraction
  only explicit is-a+basePT descriptions. Earlier/later DressDown/grantedmana
  tested. Guard finalmtime22:56:43UTC preceded FINAL inventory restart.
- Mutational10+161=171PASS: scripts binds original granted group exactOIDs,
  native prevent_all; counterloss/controlchange preserves, laterentrant/blink
  excluded; Skullcrack,hexproof,indestructible,proliferate covered. One malformed
  Purity fixture corrected toactual6/6, wave17a70PASS.
- Tamiyo/Bombardment **59 focused/related verified** including expensive101copy
  creation/100ACTUALpaidcasts checkpoint+history/save/replay, exit0
  `/tmp/fyodor-card-copy-family-101-final.log`. Paid resolving-effect casts use
  normal pipeline via narrow transient Grant('resolving'); preserves casting
  restrictions, alternative/additional costs, X, cancellation returnscopy pool.
  ForceWill life/exile, AsForetold, Fling reduction/sacrifice, Chandra noflashback,
  actualMountain tapduringpayment allpass. Waivedcopies reject anotheraltcost.
  Architectureexilecounterhelper46relatedverified. No frontend changes.
- RootForgeHeroes7+117=124PASS; exactcounter-condition rewrite preserves single
  commander-entered-thisturn target. CreatureandPW own conditions atresolution,
  Song-transformed opposingcommander legalbutgetsnocounters. RootKarn5focus+27
  outside/collection/offline regressions=32PASS; outside_game combinedgrammar
  keepsCommander903.11 outsideimportban andnativeoptional ownedfaceupartifact
  exilechoice. Otherformats manualfallback unchanged.
- Stale legacy mana tests repaired to aggregate scalar+ManaUnits, noexpected
  values weakened. Keptmana API intentionally returns scalaronly; asserted8
  exactkeptUnits instead ofnonexistent scalarpool. SourceproducedManaUnits real.

FREEZE RELEASED. Eighth active scopes:
- ROOT **Grist** nonbattlefield ownstatic type/PT, CR113.6c,613.4b,903.3.
  Canonicalfixture outside_battlefield_self_cards.json ready; drafttests
  `/tmp/fyodor-outside-battlefield-self-test-draft.py`; docsresearch
  outside-battlefield-self.md. Needs staticdefinition/layers4+7b/commandereligible,
  NOTCDA/notcopiable. FutureBF entryprobe muststop applying. Tests targetcasting,
  Reanimate/EssenceScatter/GreenSun,face-down/nonBFzones etc. Noappcodeyet.
- temur **SphinxSecondSun/YshtolaRhul** phase/step queue + saved occurrence
  chronology; reuse properuntap(phasing/stun/exert/choices), no turn reset.
  delayed nextstep must use chronologicaloccurrences not PHASES.index (extra
  end/upkeep later same turn).10canonicaltests+12cardfixture/researchprepared.
- steel **WindsAbandon/SettleWreckage** exilecontrollerLKI→basicsearchcompensation,
  tokens/commanderscount; native searchdeferredentry collectallbefore simultaneous
  entry, preserveMindcensor/Agent/privatechoices; mandatoryvsoptionalshuffle.
- carpet **EmeriaShepherd** optional conditional return destination based on
  eventland currentPlains/LKI, fixedGYtarget, native return+legalAuraattachment;
  13canonicalfixtures/research/draftprepared. No delayedhooks needed.
- counter **FrayingSanity/RavenousTrap** actual cardGYentry history (allzones,
  no tokens/copycards, repeatentriescount,laterexiledoesn'terase), explicit
  enchantedplayer current-source/LKI binding for generic recipient/value,
  native conditionaltcost alreadydelegatesconditions.parse. Nonewstorage.
- flash **Commandeer/Aethersnatch/InvertPolarity spellcontrol**: synchronize
  stackspellCardInstance.controller AND StackEntry.controller, preserveX/modes/
  owner/castpayment/history; existingretargetchooser. PermanentAura/mutate
  noStackEntry use transient aura_targets adapter; mutateownerlegalhosts after
  newcontroller. No falseFULL excluding these cases. Sourcealtcost alreadyparsed.
- palantir **DranaLinvala** borrowedabilities+taggedanycolorpermission. Existing
  abilities_of lenderderivation suppresses staticgrants/loss via_T.depth and
  discardsrecursivelyborrowedabilities; mustrepair guarded ability-origingraph,
  includeParadiseMantle/Pemmin,etc. AnycolorONLYthisstaticlentabilities, not own
  printed/othergranted. Sharedcastinghooks coordinate flashstackcontrol.

User explicitlyauthorizedsubagents. No commit/push/deploy. PreserveALLexisting
uncommittedwork. Agents pytestserial/-n2max; parentcentralizesmypy+inventory-j2.
DoNOTstopafterbatch; keepimplementing ALLremaining partialrules. Onboarding skill
unavailable again: skills.list cloud+executor returnedempty; nosetupblocker.

## Sixth parallel checkpoint VERIFIED; active seventh batch

**27,848 FULL / 4,220 PARTIAL**, commanders FULL **2,955 / 3,501**.
Inventory `/tmp/fyodor-sixth-parallel-card-rules-inventory.json`: **16 promotions, ZERO
FULL losses**: Springheart Nantuko, Vraska BetrayalSting, Alexios, WanderingArchaic//Explore,
OverpoweringAttack, BowNylea, EidolonCountlessBattles, AllOutAssault, SphinxTutelage,
Nighthowler, Ruxa, Grindstone, MuragandaPetroglyphs, CraftyCutpurse, Stilt-Man, Misinformation.
Unexpected Stilt-Man promotion validated afterward with4actualcombat/KCI/duration cases
(`/tmp/fyodor-stiltman-control-final.log` exit0), canonicalfixture, no new engine edits.
Central **160 mechanic tests +86core/history/save/privacy/library/collection tests PASS**,
plus49Springheart/tokenrelated +46optionalpayment/payment checks. Mypy **396files PASS**
(`/tmp/fyodor-sixth-parallel-card-rules-mypy-complete.log`), scopedRuff/diffcheck PASS.
Frontend **92tests +productionbuild PASS**, draw lifecycle/HUD included. All root sessions
from sixthcheckpoint closed with exitschecked; first combined attempt exit5 misspelled
Vraska filename was corrected and final160tests exited0 (actualfilevraska_betrayal.py).

Root fixed real mana prompt display regression after source tracking: production
`mana_units.visible_pool` aggregates unrestricted/riderless units for optional-payment
initial display and casting._tap_display/after_tapping. Preserved meaningful G1 display
assertion; updated only separate raw-storage assertion. Existing8wave22c counter failures
were malformed creature fixtures missingP/T; counter repaired actualVorinclex6/6,
Laezel3/3,Pir1/1, all8PASS. Architecture guard later flagged two new exile-counter paths:
palantir centralized validated replacements.mark_exiled_counters, preserved actor/grouping,
one precise guard allowance;44guard/Welder/mill casesPASS. Cand.counter ONLY denotes
Rayami-style EXILE-card counters, not permanent counters: do not apply Scales/Vorinclex.

FREEZE RELEASED; current app scopes (all authorized; no user questions needed):
- ROOT AvatarWrath complement airbend: **7focus+27combinedPASS**. Newairbend.complement
  earlyscriptshook protectsoptional target and airbendsallothers; targetref fieldMUSTbe
  `exclude_target`, included scripts._TARGET_REFS, distinctfrom `exclude` binding names
  (rename_bindings prefixes ordinaryexclude). Seven cases cover0/1,hexproof,soleillegal
  fizzle, castlock/expiry, beforecosttarget. Existingreview25b obsoleteAvatarrefusal nowFULL.
  Docs/research/chosen-airbend-complement.md, canonicalfixture+test. Appstable.
- counter_damage OjerAxonil:24focus+82relatedPASS, plus sharedguardnowfixed=>all107.
  Addedsource_colors onTurnFact default[], dynamic616floor currentpower, actualfiltered
  aggregatehistory. replace_grammar duplicatevalue mypy rootrenamedfloor_value (no behavior).
  Current NEXT LightningArmyOne appintegrated, initial6passed, expanded12running.
  Typed timed_damage module/replace_record record lifespanNEXTTURN must be shared by
  modern+legacypruning; survivesoriginalcontrollerleaving untilskippednextseat (CR800.4m).
  Also fixed actual Ruxa regression: ability_statics _grants calledattached_rule schema
  lackingp/t; reorderedability-sensitivewho check BEFORE_grants. exactAura+24noability
  **25PASS**. Preserve this correction. Lightning stillinverification.
- steel_hellkite Harness/Infinity COMPLETE:25focus+162related=187PASS, finalMindtarget
  strengthen1PASS. choicesHarnessed publicdesignation resetszone, survivescopy/control/
  phasing, noncopiable; InfinitySTATIC conditionalselfgrant, sourceOID checked. SourceStone
  selfexileascost/Songabilityloss/Stifle/Cage covered. Appstable/freeze-ready.
- flashback_choices AncientBrass/Bronze COMPLETE:11focusPASS,220selectedverified after
  staleNehebrawmanaassertcorrected via mana_pool; full88action-memorymodulePASS.
  reflexive_roll.py captures actualsinglefinalroll into genuine second trigger event.amount,
  Xevent targets/groupbudgets; realcounteroriginal/reflexive,Pixieignoredlowest etc.
  Current NEXT LordOfPain typed player-exclusion Selector+binding/parser appintegrated;
  initial7:5pass,2BlazeXtests corrected to p2sorcerymain phase, rerunning. It excludes
  triggeringcaster, not sourcecontroller; eventMV/X/LKI alreadyexisting.
- temur_riders GreatTrainHeist COMPLETE:10focus+104related=114PASS. targeted_damage_watch
  usesboundchosenopponentid andsourceyoucreatures; phasecondition, noextra-main, allmodes.
  Genericwatches source-disappeared fallbackfromLKI fixes copiedspellwatch persistence.
  Current NEXT GetawayGlamer+OneLastJob COMPLETE16focusPASS,438/439relatedPASS; sole
  schemafailurewasRuxaabove andcounterverified. extremes typedobjectcomparison atresolution;
  languagehostgrammar +effects._return_cards host_choice +attachments nontargetlegalhost
  suspension. Aura nohoststaysGY, Equipmentnohostentersunattached, newlyreturnedcreature
  validhost, Vehiclecannotcrewbetweenmodes,shroud/protectionhost rulesalltested. Appstable.
- carpet_flowers ContainmentPriest+HallowedMoonlight COMPLETE **238PASS**,21focuswithin.
  creature_entry_redirect sharedpre-entry BFprobe inclcopy/animation/castfact; freecastallowed,
  copiedspelltoken Priestallows/Moonlightexiles; tokenscreatedDIRECTEXILE(optionalCreateToken
  zone) countascreatedforSpringheartbutnoETB. Ownincominglayer4staticsprobe fixedHeliod
  (SunCrownedW+existing4=>creatureexiled,existing3=>noncreatureallowed); incomingcontroller
  counts, sourcecoentrantsnotaffected. Appstablefrozen; futureOneLastJob attachment hooks
  coordinated withtemur. No heavynewcrosscase neededcastcardcopies _note_cast nonempty.
- palantir card-copy family ACTIVE/lastlargework: existing707.12 scaffoldalreadyexisted;
  TaleTamiyoIV uniontargets/exile/copypaid +ArcaneBombardment randomGYexile/source-linked
  accumulatingcopies/freecast, IsochronFULLbaseline usedregression.14initialnormal/layout
  casesPASS+4edges PASS inclTamiyoPWtokenloyalty,paidBlazeX41(exactcost/damage),splitIce,
  MDFCJwari actualcast, no-mana-cost exclusion, sourceblink/partialillegal targets.
  101-copycreationcheckpoint/100castcontinuation+paidcancelreturnheavytestsongoing.
  Removed99anynumberlimit, copiedcardcreationcheckpoint64+stepbudget, paidX >40native
  numericannouncement, non-normal split/MDFC supporttested. Mypycopying optionalCardInstance
  collision fixed byowner. NEW discovered realpaidpermissionaltcostgap: userallcardsgoal
  requiresTamiyo-copyForceWill alternative life/exile vsnormalcost; explicitlyAUTHORIZED
  owner to implementreuse normalaltchooser ONLYpaidpermissions, waivedcopiesstillreject
  secondalternative. This is necessary, do notclaimFULLwithknownmanualbranch. Appnotyet
  finalfreeze-ready whilealtcostwork/testscopycastscontinue. Coordinates entryenginehooks
  withcarpet; source_link marker makesaccumulatingexiled_with validsameability.

No active inventory currently. Early seventhmypy401 hadonly2errors: replace_grammar
valuealreadyfixedroot, copyingvaralreadyfixedpalantir; finalmypy notrunafterlatermodules.
No seventh coverage claims yet. Nextcheckpoint must freeze imported app files, runfull
Commanderinventory -j2, comparepromotions/noFULLloss, meaningfulcombinedtests+types+Ruff.
No fullbackendsuite; agents serial/-n2 max. Frontend rerunonlyifnew UI changes justify.

User specificallyauthorizedsubagents; sixslots active. Completedagent needsfollowup_task,
not send_messagealone. Do not commit/push/deploy. PreserveALLpre-existinguncommittedwork.
User wants ALL remaining partialrules + offlineimportedlibraries/privatecollection (already
implemented and verifiedinbaseline); DO NOT END afterbatch. Keepcontinuing.


## Active sixth batch (continuation; latest VERIFIED count still 27,832 / 4,236)

Root central **63 tests PASS** for Misinformation6/Bow9/noabilities24/conditionalcombat10/
jointpumps14 (`/tmp/fyodor-sixth-parallel-card-rules-regressions.log`), root ordered-library
**141 PASS** (`/tmp/fyodor-ordered-graveyard-library-regressions.log`). Early mypy391pass
BEFORE later mill/draw/Archaic/Nantuko/Alexios modules; rerun final when stable. Frontend
new draw HUD/intent/type changes: **92 tests PASS + production build PASS**, logs
`/tmp/fyodor-mandatory-draw-frontend-{tests,build}.log`. No inventory-sixth yet.

Stable tested scopes:
- root ordered targetGY/library grammar+explicit controller chooser, Misinformation6;
  both top and bottom use existing private order convention, bottom first is bottommost.
- flashback activated-modal fixed groups:310selectedPASS,9Bowfocusall4modesPASS.
- counter noabilities Ruxa/Muraganda:385selectedPASS +3Forestintrinsicmanaedges =388;
  24focusedPASS. Two stale quoted_grants manaassertions usemana_pool now.
- temur conditionalextra combat:94PASS(10new), bothOverpower/AllOutFULLlocal.
- carpet jointpumps Nighthowler/Eidolon:14focus+76relatedPASS+2stack0/0assertsrerunPASS.
- steel Vraska exactTreasuretransform+poison-topup:32focus+139relatedPASS; sameeffect
  quotedgrantwipe fixedstrict< vs<=, optionalContinuousEffect artifactsubtypes.

ONGOING imported implementations (don't freeze without coordination):
- palantir mill_pair_repeat.py +RulesState.draw_reason, lifecycle/plan/view/visibility,
  frontendRulesHud/intents/types. Last23/24edgecasespassing, finaltestexpectationfixed;
  relatedregressionsrunning. 616allroutespreparedbeforeactualmoves, fixedcontextrewind,
  bounded32iteration checkpoints. Narrow mandatoryloop proof now uses SECRET state
  safely(serveradjudication) with genericdrawreason, allremainingcardsmandatoryselfshuffle,
  DP proves everypossiblebatchhasqualifyingpair, nooptional/riderescape. Covers3+cards
  andBruvac. Tamiyo draw-prohibitedloop handlesMaralen. Don'tlabelunknownrandomstatesdraw.
- temur Alexios:13focusPASS; genericcant-sac checks costs/resolution/native-mana/choice/
  edict/simultaneousWelder +SagaSBA andpay_or_sacrifice; actualcounterputterevent_player.
  ExtraSaga/Weldercasespending. Welder unsacrificableoutgoingSTILL returnsincoming ifboth
  targetslegal(CR609.3/officialruling); noearlygateoncan-sacrifice.
- carpet SpringheartNantuko +approvedboundedCraftyCutpurse token-creatorreplacement.
  Typedliveattachedhost(oldsourceOID), optionalpayment/copy, anyactualtokenCREATEDBYYOU
  fallback; originaltriggercontrollerevenifsourcecontrolchanges; LKIhostifmana-sacrifice.
  Actualtoken-entryprohibitions notexpanded(hithertoPARTIAL); emptybindingpredicatecase.
- flashback WanderingArchaic/Explore:15expandedcasesrunning; frontpay/copy/LKIpasses.
  BackstagedAPNAPprivate look/reveal choices, immediatechosencardreveals, THEN all
  hand/random-bottommoves, THEN life3evenempty/none. Noexistingcopyenginechanges.

Prepared NEXT scopes HOLD imported app edits until nextcheckpoint:
- counter OjerAxonil/TemplePower:14casesprepared; dynamicfloor replacement sourcepower
  readat616applicability, sourcecolors/combat/allrecipients historicaldamage aggregate;
  TurnFact.source_colors defaultoldsavecompat. PreserveDragonCultist per-source count.
- steel Harness/Infinity SoulStone+MindStone: publicchoices Harnessed designation resets
  onzonechange, survivescopy/control/phasing, NOTcopiable; InfinitySTATIC grantsnextability
  conditionally atlayer6, NOTintervening-if trigger. CR701.64/702.186. GenericHarnessself
  primitive checksoriginalOID, statics/static_conditions hook, no schema/layers needed.
  Canonicalfixtureprepared. OnlytwoInfinitycardsinDB. Hold app edits until release.
- root AvatarWrath future complement airbend: Oracle fetched /tmp/fyodor-avatar-wrath-oracle.json
  only, NO app/test/fixture edits yet. Existingairbend lacks explicitexcludedchosen target;
  chosen0=>all, chosen1illegal=>wholefizzle, restrestrictions/exileselfalready supported.

No commits/pushes/deployments. Preserve all old uncommitted work. All agents authorized
by user 'use subagenst'. Reactivate COMPLETED agents via followup_task (send_message
alone does not trigger completed agents). Continue all remaining PARTIAL work, no final.


## Fifth parallel batch: six verified promotions

**27,832 FULL / 4,236 PARTIAL**, commanders FULL unchanged **2,952 / 3,501**.
Inventory `/tmp/fyodor-fifth-parallel-card-rules-inventory.json`: exactly six promotions,
no FULL losses: Full Throttle, Overlord of the Hauntwoods, Call Forth the Tempest,
Hit the Mother Lode, Demonic Counsel, Matzalantli // The Core. Central72focused +96core/
mana/privacy/history checks pass. Agent checks: Overlord173, Matz222, Tempest156,
FullThrottle84, MotherLode17focus+51related; rootDemonicCounsel383tutor/conditional.
Mypy **388 app files** PASS (`/tmp/fyodor-fifth-parallel-card-rules-mypy-complete.log`),
Ruff and whitespace pass. Inventory/central logs use fifth-parallel-card-rules prefix.

Follow-up type corrections: discover decision.resume explicit non-None guard (17focus
rerunpasses), filterloop variable filter_ability. Deleted-Treasure remaining-source guard
fixes actual automatic filter use of sacrificed mana sources. Final steel40focused +126
related pass; additional2Rainhistorical firstqualifying cascades pass. Public mana fold
is linear. Filter planner separates native activation/spell payments and enumerates
explicit activation input color assignments; actual GG Prairie+Forest+Island case,
2filters/leftovers, Treasure tags, Halllife/haste, etc pass. Known broader bounded
restricted-mana feasibility limitation documented; invalid final payment rejects atomically.

Freeze RELEASED; sixth scopes below are now AUTHORIZED to implement (root sent agents
followup_task where completed, avoiding idle send_message loss). Steel next Vraska
BetrayalSting Treasure transformation + poison top-up9; coordinate layer edits withcounter.

Sixth-batch scopes (prepared tests, implementation now proceeding):
- root: ordered targeted-GY-to-library grammar (explicit controller chooser); six
  Misinformation cases + canonical Bow/Misinformation fixture and research prepared.
  No engine hooks yet. Existing to_library defaults OWNER chooser; explicit 'in any
  order' must request CONTROLLER (Misinformation official ruling). Preserve default.
- flashback_choices: activated modal fixed target groups in modal_abilities.py;
  nine Bow cases prepared using root fixture. Reuse casting.choose_targets/modal_groups,
  modal_effects(grouped=True), Announced.entry grouped descriptor. Keep activated
  X/total/division/complex-header refusal. No app changes yet. Reactivate completed agent.
- counter_damage: layer7 no-abilities anthems for Ruxa/Muraganda; 16 cases prepared.
  Shared predicate must count surviving keyword/counter and granted nonkeyword abilities;
  pure P/T effects reselect after layer6 grants, keep ability-sensitive layer6 refused.
- temur_riders: Overpowering Attack + All-Out Assault; 10 preparedcases; composable
  controller-qualified attacked selector, trailing extra-main grammar, exact once-this-turn
  you_attack delayed.wrap_when. No broad watches changes needed.
- palantir: Grindstone/Tutelage/Tamiyo latest-mill pair repeat family RESEARCH ONLY.
  Mandatory loop support absent: loops.CAP1000 silently stops; no game draw field.
  Need resumable replacements, CR732.4/104.4b (NOT CR727), explicit adjudication,
  no unbounded synchronous loop or false completion. Current mill captures early before616.
- carpet_flowers: Mother Lode done; available for next family research.
No commits/pushes, all uncommitted work preserved. Do not stop at a batch.


## Fourth parallel batch: eleven verified promotions

**27,826 FULL / 4,242 PARTIAL**, commanders FULL **2,952 / 3,501**.
Inventory `/tmp/fyodor-fourth-parallel-card-rules-inventory.json`: exactly eleven
promotions and no FULL losses: Tibalt's Trickery, The Darkness Crystal, Sephiroth,
Invasion of Ikoria // Zilortha, Brass's Tunnel-Grinder // Tecutlan, Delina,
Thousand Moons Smithy // Barracks, Indomitable Might, Everflowing Well // Myriad Pools,
Siege Behemoth, Pull from Eternity. Central **249 unique tests verified** (153 gameplay,
history/save/library/collection checks, 96 mana-source/stack/privacy checks). One old
Spawn mana assertion corrected to aggregate plain pool + provenance units; isolated
rerun passes. Mypy **386 app files**, scoped Ruff and whitespace pass. Logs use
`/tmp/fyodor-fourth-parallel-card-rules-*`. All owned canonical fixture audits completed:
root123, rider74, carpet50, counter60, others previously canonical and verified.

Mana source IDs now retained for all known-source floating mana; public pool display
merges unrestricted/riderless units. Mana tests must use `tests.game_helpers.mana_pool`
for aggregate pool assertions. Includes pre-transform/Stage source identity, >1000 mana,
face-down public copy recipes (morph/disguise), prototype live/LKI, firebending and
Spirit Guide provenance. Agent steel discovered a follow-up: automatic filter activation
costs currently enter spell spent-source accounting; fixing this plus O(N²) public pool
fold in next batch before further checkpoint. No false claim that these edge fixes are
already verified. Prior 31 focused +83 kept-mana +175 related cases otherwise pass.

Freeze released. Current fifth-batch scopes:
- root: Demonic Counsel, existing conditional tutor grammar `any card`; five focused pass,
  broad tutor/condition regressions running. Canonical fixture and new tests.
- counter_damage: Overlord of the Hauntwoods generic every-basic-land-type token grammar;
  14 focused pass, combined173 regressions running (old mana/equip assertions corrected).
- flashback_choices: Matzalantli permanent card-type count in values/conditions.
- palantir: Call Forth the Tempest total MV of other spells cast this turn (values/history).
- carpet_flowers: Hit the Mother Lode discover continuation + discovered card current MV.
- temur_riders: Full Throttle two consecutive extra combats + repeating turn combat watch.
- steel_hellkite: follow-up filter-cost spell payment provenance + linear public mana fold.
No individual inventory/mypy, serial/-n2 tests maximum, preserve all uncommitted work.
No commits/pushes/deployments. Continue remaining PARTIAL rules after each checkpoint.


## Third parallel batch: seven verified promotions

**27,815 FULL / 4,253 PARTIAL**, commanders FULL unchanged at 2,950 / 3,501.
Exactly seven promotions, no FULL losses: Ezuri's Predation, Lethal Scheme,
Shatterskull Smashing // Shatterskull the Hammer Pass, Comet Storm, Goblin Welder,
Twinning Staff, Strength of the Tajuru. Central **161 combined tests pass** (including
engine/history/snapshots/save migration), mypy **385 app files**, scoped Ruff and
whitespace pass. Inventory `/tmp/fyodor-third-parallel-card-rules-inventory.json`.
Central logs `/tmp/fyodor-third-parallel-card-rules-{regressions,mypy-final}.log`.
Mypy initially required explicit return None in widened after_entry return type; fixed.

Agent validations: Staff23focus+140copyregressions; Lethal14focus+31keyword actions;
threshold division20focus+87prior; multikicker19focus in166selected; Ezuri11focus+69
token/replacement; Welder30focus in182selected. All replay/save-load. Welder supports
true simultaneous per-card Move.routes, pre-event entry/replacement environment,
controller/owner routes, 616/entry prompts, and frozen entry counter plans. Independent
edges caught and fixed generic 603.10 boundary eligibility: entrants do not see lookback
death events and departed sources do not see forward ETB; from-anywhere graveyard
triggers still look forward (Gitrog guard). Cage blocks while simultaneously sacrificed,
Orb gone permits Skyscanner ETB, outgoing creature counts for entering Journal, etc.
Lethal adds APNAP controller-chosen connive order and fixes connive event timing after
discard/counters including paused replacements. Shatterskull permits zero targets at any
X (115.6/601.2c-d), divides 2X upfront for X>=6, keeps printed X, loses illegal shares.
Staff replaces each nonzero spell-copy EVENT once, with extra-copy ordering/retargeting,
storm/casualty/Zada/Mirrorwing correct controller, excludes card/ability copies.

Freeze ended. Current six agents:
- temur_riders: Tibalt's Trickery (counter_random_recast.py, scripts/effects hooks).
- counter_damage: The Darkness Crystal linked exile targets (exiled_with + target API
  source_object propagation to effects/copying, tests).
- carpet_flowers: group optional unblocked damage permissions (Zilortha/Invasion Ikoria,
  Siege Behemoth, Indomitable Might; combat.ask_split). Ruxa remains PARTIAL for anthem.
- flashback_choices: Sephiroth as-transform emblem (atomic keyword_actions.transform and
  day/night hooks, not entering back; transform_emblems.py).
- palantir: Delina repeat-die token copies (optional_repeat_roll.py, scripts/effects hooks).
- steel_hellkite: exact spent mana-source OID cast triggers for Tecutlan/Barracks/Myriad
  Pools. Must retain manual floating identity even BEFORE transform/copy (Stage case).
No individual inventory/mypy; parent centralizes. Tests serial/-n2 on shared CPU4.
No commits/pushes. Preserve all pre-existing and new uncommitted work.


## Second parallel batch: seven verified promotions

**27,808 FULL / 4,260 PARTIAL**, commanders FULL unchanged at 2,950 / 3,501.
Exactly seven promotions, no FULL losses: Tezzeret, Cruel Captain; Mount Doom; Scourge
of the Throne; Rain of Riches; Valakut Exploration; Trinisphere; Tezzeret the Schemer.
Central **149 combined tests pass**, mypy **378 app files**, Ruff/whitespace pass.
The Schemer was an additional promotion from the generic quoted-emblem parser fix;
all 14 both-Tezzeret focused cases pass, including five new Schemer cases. Inventory:
`/tmp/fyodor-second-parallel-card-rules-inventory.json`; central logs use same prefix.
Mypy initially found only local name collisions in group_choice.py/spell_symbol_choices.py;
parent renamed keep_n/keep_key and available_life, final mypy passes. No behavior changes.

Trinisphere uses PreparedCost stages with concrete hybrid/Phyrexian choices before
reductions and the final floor before assist/lock/payment substitutions. Normal/free paths
and hints share this order; life reservations reject impossible payment but permit equality.
31 own focused cases + 5 parent edge cases pass, 180 selected regressions passed, then
47 focused/Phyrexian cases passed after the life-hint fix. Edges include multiple sources,
actual Reality Ripple phasing, Ensoul/Darksteel Mutation ability loss/restoration, offering,
colored-only reduction before spending permission, Krrik, free resolving casts, helpers,
assist and locked cost after sacrificing the sphere for mana. Official rulings research:
`docs/research/spell-mana-floor.md`. Other completed agent checks: Mount61, Scourge94,
Rain83, Valakut49, Tezzeret42 plus Schemer5; all replay/save-load.

Freeze ended. All six agents now implement the next set: steel_hellkite = Twinning Staff
(copy event batches, permissions tiny hook); temur_riders = Shatterskull Smashing
(threshold_division module, targets divide_total/free_limits + scripts hook);
counter_damage = Lethal Scheme (convoke_connive module, keyword_actions queue + correct
postprocess connive event, scripts hook); flashback_choices = Comet Storm/Strength of
the Tajuru (per-multikick target group, kicked_instead, parser hook); carpet_flowers =
Ezuri's Predation (create-token binding and simultaneous fight assignment new primitive);
palantir = Goblin Welder (true simultaneous mixed-destination move pipeline, replacements).
Parent coordinates integration and centralized inventory/mypy; agents run focused tests
serial/-n2 maximum. No individual inventory/mypy. Preserve all prior uncommitted work.
Executor briefly disconnected; immediate retry recovered, saved files/logs intact.


## Parallel card-rule batch: eight verified promotions

**27,801 FULL / 4,267 PARTIAL**, commanders FULL unchanged at 2,950 / 3,501.
Eight promotions, no FULL losses: Steel Hellkite, Carpet of Flowers, Palantír of Orthanc,
Priest of Forgotten Gods, All Will Be One, Temur Battle Rage, Call the Coppercoats,
and Roar of Challenge. Central combined tests: **122 pass**, mypy **369 app files**,
Ruff and whitespace pass. Inventory `/tmp/fyodor-parallel-card-rules-inventory.json`;
logs `/tmp/fyodor-parallel-card-rules-{regressions,mypy}.log`.

User explicitly authorized subagents; six agents now collaborate, sharing CPU quota4.
No commits/pushes. Preserve all pre-existing uncommitted changes. Standalone agent tests:
Palantír/Gearhulk24, Temur/Roar+related154, counter-related171, Coppercoats+related101,
Priest10focused+132related, flashback choices8+15Catalyst. All replay/save-load.
Shared fixes include multiple native/granted flashback announcements, player counter
putter attribution (including infect), counter-kind event grouping, restricted opponent
target union, per-source combat damage history destruction, source/ability mana history,
summing counts across legal player targets, and ability-word riders binding prior targets.
Related malformed fixtures repaired: wave4g real creature P/T and conditions Goblins1/1.
Post-inventory runtime fix now verified: counter_amount grouping calls
trigger_multipliers.joined after summing. All 11 counter-damage focused tests and 65
trigger-multiplier regressions pass, including real Opalescence + Maskwood Nexus +
Harmonic Prodigy (two counters produce two triggers for two damage each).
Next researched gaps: Mount Doom (group_choice parser), Scourge of the Throne
(intervening-if attack/highestlife), Trinisphere (shared cost-order refactor, avoid simple
floor patch). Resume agents after freeze; then reverify integrated changes.


## Chosen opponent draws

Baleful Mastery is FULL: **27,793 FULL / 4,275 PARTIAL**, commanders FULL unchanged
at 2,950 / 3,501. Exactly one promotion, no FULL losses. Nine focused scenarios are
included in 386 passing selected regressions; mypy (365 files), Ruff and whitespace pass.
Typed grammar reuses choose_opponent and the ordinary draw/replacement pipeline: the
caster chooses at resolution without targeting. Tests cover choosing either opponent,
hexproof, Notion Thief, normal/alternative/free casts, countering, illegal only target,
replay/save-load and an in-progress resolution choice roundtrip. Inventory:
`/tmp/fyodor-opponent-draw-inventory.json`.


## Maximum controlled count among players

Cavern-Hoard Dragon and Investigator's Journal are FULL: **27,792 FULL / 4,276
PARTIAL**, commanders FULL unchanged at 2,950 / 3,501. Exactly two promotions, no
FULL losses. Thirteen focused scenarios are included in 256 passing selected regressions;
mypy (365 files), Ruff and whitespace pass. Shared values compute the largest individual
board count, excluding the caster for opponents and retaining simultaneous-entry exclusions.
Tests cover colored-cost floors, multiplayer maxima, fixed entry counters, Solemnity,
Vorinclex, Journal's actual draw activation, simultaneous Open the Vaults returns and
replay/save-load. Updated an obsolete refusal assertion from the earlier Luxior work to
positively check counters on the equipped creature. Inventory:
`/tmp/fyodor-player-max-counts-inventory.json`. Continuing Baleful Mastery.


## Flashback cost modifiers

Catalyst Stone is FULL: **27,790 FULL / 4,278 PARTIAL**, commanders FULL
unchanged at 2,950 / 3,501. Exactly one promotion, no FULL losses. Fifteen focused
scenarios and 89 selected regressions pass; mypy, Ruff and whitespace pass. Typed
flashback modifiers apply increases before generic reductions, preserve colored and
nonmana costs, and cover native and Snapcaster-granted flashback, multiplayer, Sphere
of Resistance, source departure, replay and save-load. Hand and free casts are unaffected.
Inventory: `/tmp/fyodor-flashback-cost-modifiers-inventory.json`.


## Casualty X and copiable starting loyalty

Ob Nixilis, the Adversary is FULL: **27,789 FULL / 4,279 PARTIAL**, commanders FULL
unchanged at 2,950 / 3,501. Exactly one promotion, no FULL losses. Sixteen focused scenarios
are included in 217 passing selected regressions; mypy (363 files), Ruff and whitespace
pass. Official 2022-04-29 rulings confirm X is chosen, and sacrifice power may exceed X.
A private paginated X announcement resumes normal/free casting and supports cancellation.
The casualty copy loses legendary and has copiable starting loyalty X. Tests cover lower
X than creature power, insufficient power, X=0, decline, Doubling Season, Counterspell,
Stifle, pagination, Omniscience, Electrodominance's resolving free cast, Clever Impersonator
copying starting loyalty rather than current counters, and replay/save-load. Shared fix:
StackMemory permits an absent scripted entry, retaining normal permanent spells for copies
after countering (normal permanent resolution stays on its ordinary path).
Inventory: `/tmp/fyodor-casualty-x-inventory.json`; research: `docs/research/casualty-x.md`.
Next: Catalyst Stone's modifiers to flashback costs. Rulings API returned no records:
`/tmp/fyodor-catalyst-stone-rulings.json`.


## Waterbending ward costs during resolution

The Unagi of Kyoshi Island is FULL: **27,788 FULL / 4,280 PARTIAL**, commanders
FULL **2,950 / 3,501**. Exactly one promotion, no FULL losses. Twelve focused scenarios
are included in 253 passing selected regressions; mypy (362 files), Ruff and whitespace
pass. CR 701.67a/702.21a: resolution payments accept one waterbend cost, ask the actual
payer which untapped artifacts/creatures help, and pay the remaining generic mana with
those helpers excluded as mana sources. Affordability tries legal subsets when a helper
could instead produce mana (Sol Ring). Tests cover all payment mixes, none, summoning
sickness, tapped/unaffordable helpers, decline, double-use prevention, helper controller
changes, atomic revalidation and replay/save-load. Inventory:
`/tmp/fyodor-waterbend-ward-inventory.json`. Continue Ob Nixilis, the Adversary.
Research fetched: `/tmp/fyodor-ob-nixilis-rulings.json` (Scryfall). X is CHOSEN and a
creature with power >= X is sacrificed; copy starting loyalty is chosen X, not its power.


## Fixed damage dealt by each matching permanent

Sarkhan the Masterless is FULL: **27,787 FULL / 4,281 PARTIAL**, commanders FULL
unchanged at 2,949 / 3,501. Exactly one promotion, no FULL losses. Thirteen focused
scenarios are included in 88 passing selected regressions; mypy (361 files), Ruff and
whitespace pass. A typed fixed-damage form reuses the existing simultaneous per-source
damage primitive. Attacks on you or your planeswalkers trigger per attacking creature;
current controlled Dragons are selected at resolution, with individual lifelink/deathtouch
and no damage from a departed source. Empty/multiple sources, other defenders, damage
before blockers, Murder responses and replay/save-load pass. Inventory:
`/tmp/fyodor-each-source-fixed-damage-inventory.json`. Next: Unagi's waterbend ward.
Initial eleven waterbend scenarios pass; helper control-change revalidation is running.


## Equipment animating its host and counting host counters

Luxior, Giada's Gift is FULL: **27,786 FULL / 4,282 PARTIAL**, commanders FULL
unchanged at 2,949 / 3,501. Exactly one promotion, no FULL losses. Nine focused scenarios
are included in 165 passing selected regressions; mypy (361 files), Ruff and whitespace
pass. All 92 frontend tests and production build pass. CR 208.5/301.5/613.1d: equip
planeswalker targets an owned-controller planeswalker without requiring it already be a
creature; attachment legality probes the immediate animation without mutation. Layer 4
removes planeswalker and adds creature, with absent printed P/T treated as 0/0. All host
counters contribute to the bonus; Equipment counters do not. Loyalty activations, damage
preserving loyalty, counter changes, zero-counter death, re-equipping, destroying Luxior,
illegal targets, replay/save-load and the equip-planeswalker menu pass.
Inventory: `/tmp/fyodor-equipment-animation-inventory.json`. Next: Sarkhan the Masterless.


## Protection from counter-bearing permanents

Geyadrone Dihada is FULL: **27,785 FULL / 4,283 PARTIAL**, commanders FULL unchanged at
**2,949 / 3,501**. Exactly one promotion, no FULL losses. Fourteen focused scenarios
are included in 134 passing selected regressions; mypy (360 files), Ruff and whitespace
pass. Protection reads public object metadata (battlefield status and positive counter
kinds) separately from copiable characteristics. Target checks use the same source object
or its LKI, including death, copies and modal triggers. Real loyalty marking, friendly
and enemy sources, different/removed counters, instant spells, Murder responses, combat
damage, Sarkhan animation, Basilisk Collar falling off and flying blockers pass with
replay/save-load. Inventory: `/tmp/fyodor-counter-protection-inventory.json`.
Next: Luxior's host-counter pump, permanent animation and equip-planeswalker targeting.
Prepared `equipment_animation.py` and fixtures are not integrated yet.


## Reconfigure with a choice of mana or energy

Razorfield Ripper is FULL: **27,784 FULL / 4,284 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Sixteen focused scenarios are
included in 115 passing selected regressions; mypy (360 files), Ruff and whitespace pass.
All 91 frontend tests and production build pass. CR 602.2b/702.151a: both synthesized
reconfigure activations announce a complete mana/energy cost before targets and use shared
taxes, reductions, timing, availability and atomic payment. Chosen alternatives survive
resume, cancellation pays nothing, Stifle retains payment, and creature-dependent reductions
stop after attachment. Both source/host attack triggers use the new energy total. UI offers
both abilities at their server indices. Inventory: `/tmp/fyodor-alternative-reconfigure-inventory.json`.
Continue Geyadrone Dihada: counter-dependent protection and LKI targeting are implemented;
expanded gameplay tests are running (Sarkhan animates Dihada for attachment/blocking checks).


## Counter costs on opponents' permanents

Sheltering Ancient is FULL: **27,783 FULL / 4,285 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Eleven focused scenarios are
included in 141 passing selected regressions; mypy (359 files), Ruff and whitespace pass.
Counter costs may select an opponent's creature while sacrifice costs retain ownership
restrictions. CR 702.24a: repeated age costs choose separately and may put counters on
the same creature repeatedly; payment remains atomic. Tests cover separate opponents,
Solemnity, no eligible opponent, decline, Vorinclex's payer-based doubling, effect-only
Doubling Season and replay/save-load. Long repeated-cost labels are compacted to avoid
the decision label length limit. Inventory: `/tmp/fyodor-opponent-counter-cost-inventory.json`.
Next: Razorfield Ripper's alternative reconfigure cost (initial 18 regressions pass).


## Modular—Sunburst

Arcbound Wanderer is FULL: **27,782 FULL / 4,286 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Nine new focused scenarios
plus existing modular coverage and selected keyword/cost regressions pass; mypy (359 app
files), Ruff and whitespace checks pass. All 90 frontend tests and production build pass.
CR 702.43a/702.44c: entry uses distinct mana colors spent, always as +1/+1 counters;
the ordinary modular death trigger reads actual last-known counters. Colorless payment,
Vorinclex, Solemnity, Murder, reanimation and replay/save-load pass. Inventory:
`/tmp/fyodor-modular-sunburst-inventory.json`. Next: Sheltering Ancient's upkeep cost.


## Unearth through the shared activated-ability payment path

Salvation Colossus is FULL: **27,781 FULL / 4,287 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Fourteen focused scenarios are
included in 79 selected passing regressions; mypy (359 app files), Ruff and whitespace
checks passed. Mana and energy unearth now use a synthetic graveyard activated ability,
sharing payment, timing, activation taxes and available-action checks. Energy is paid
atomically with any mana tax; Stifle retains the payment and permits a later activation.
Haste, attack buff, vigilance, cleanup expiry, delayed exile, bounce replacement, new-object
safety and standard mana unearth (including Suppression Field) pass with replay/save-load.
Inventory: `/tmp/fyodor-unearth-energy-inventory.json`. Continue Arcbound Wanderer.

## Equip costs based on the chosen creature's counters

Warrior's Blades is FULL: **27,780 FULL / 4,288 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Fifteen focused scenarios are
included in 217 selected passing regressions; mypy (358 app files), Ruff and whitespace
checks passed. All 89 frontend tests and production build pass. Equip's own cost change
reads the chosen creature's specified counters; its initial estimate considers legal own
creatures, and the exact cost locks after targets are chosen. Tax-before-reduction order,
zero floor, other counter kinds, unchosen/shrouded creatures, later counter changes, real
entry damage/life and replay/save-load pass. The card menu now recognizes crew/equip lines
with trailing rules sentences; server availability disables restricted crew after use.
Inventory: `/tmp/fyodor-target-counter-equip-inventory.json`. Continue Salvation Colossus.

## Reductions of the buyback component

Memory Crystal is FULL: **27,779 FULL / 4,289 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Fifteen focused scenarios are
included in 115 selected passing regressions; mypy (358 app files), Ruff and whitespace
checks passed. Global keyword-cost statics are no longer classified as keyword abilities.
The buyback mana component is reduced before joining the spell's other costs, so excess
reductions never spill into the base spell or X. Global scope, multiple Crystals, colored
buyback, nonmana buyback, no-buyback casts, countered spells, Crystal bouncing itself and
loss of its discount for the next cast pass with replay/save-load. Existing explicit manual
refusal of buyback during the separate free-cast resolver is unchanged. Inventory:
`/tmp/fyodor-buyback-cost-reduction-inventory.json`. Continue Warrior's Blades.

## Reduced disguise costs and private face-up actions

Fugitive Codebreaker is FULL: **27,778 FULL / 4,290 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Nine focused scenarios are included
in 128 selected passing regressions; mypy (357 app files), Ruff and whitespace checks passed.
All 88 frontend unit tests and production build pass. Disguise reads its own graveyard-based
reduction only for the face-up special action, with generic reduction floored at zero. The
face-down casting cost remains {3}; colored mana remains mandatory. Own instant/sorcery
count, split-card counting, foreign/nonspell exclusion, live graveyard changes, turn-up
trigger and replay/save-load pass. Authorized controllers receive private face-up methods
and current costs in stats; opponents receive none. The menu now offers disguise casting
and the server-calculated face-up options, preserving the legacy morph fallback.
Inventory: `/tmp/fyodor-reduced-disguise-inventory.json`. Continue Memory Crystal.

## Restricted crew activations

Luxurious Locomotive is FULL: **27,777 FULL / 4,291 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Nine focused scenarios are included
in 210 selected passing regressions; mypy (356 app files), Ruff and whitespace checks passed.
Crew keyword parsing accepts understood activation restrictions; validation and available
activation lists share restriction checks, and successful restricted crew costs record their
use before the ability resolves. Countered abilities retain usage; failed costs do not.
Control changes, new turns, new objects, multiple crewers producing Treasures, ordinary
unrestricted crew and replay/save-load pass. Inventory:
`/tmp/fyodor-restricted-crew-inventory.json`. Continue Fugitive Codebreaker's disguise reduction.

## Keyword/name classification and other attached Auras

Unleash Shell and Daybreak Coronet are FULL: **27,776 FULL / 4,292 PARTIAL**,
commanders unchanged at 2,949 / 3,501. Exactly these two promotions, no FULL losses.
Sixteen focused scenarios are included in 266 selected passing regressions; mypy
(356 app files), Ruff and whitespace checks passed. Unleash requires its actual keyword
form, preventing a damage spell's name from being swallowed as a keyword. Qualified
attachment selectors count an Aura/Equipment other than the source; the shorter attachment
relation parser excludes these phrases. Tests cover Shell's creature/planeswalker damage,
controller changes, departed targets, actual unleash preservation; Coronet casting,
pre-payment rejection, Equipment exclusion, self exclusion, two Coronets, Aura departure/
reattachment, noncast entry and shroud, replay/save-load. Inventory:
`/tmp/fyodor-keyword-name-and-aura-inventory.json`. Continue Luxurious Locomotive.

## Temporary commander entry and delayed return

Hellkite Courser is FULL: **27,774 FULL / 4,294 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Nine focused scenarios are
included in 110 selected passing regressions; mypy (356 app files), Ruff and whitespace
checks passed. Optional owned-commander selection uses the existing entry/haste/delayed
binding pipeline; return_card now explicitly supports an owner's command-zone destination,
including from the battlefield. Entry is not casting and adds no tax. Activated haste,
declining, partner selection, next-end-step timing, lasting haste, source departure, control
change, blink/new-object safety, choosing to keep a dead commander in the graveyard, replay
and save-load pass. Inventory: `/tmp/fyodor-temporary-commander-entry-inventory.json`.
Continue remaining keyword gaps: Unleash Shell classification and Daybreak Coronet.

## Exile power feeding a nontargeted counter choice

Astarion's Thirst is FULL: **27,773 FULL / 4,295 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Thirteen focused scenarios are
included in 127 selected passing regressions; mypy (355 app files), Ruff and whitespace
checks passed. Typed exile binding preserves battlefield power for the existing commander
choice and counter pipeline. Current pumps, negative power, tokens, Vorinclex, Solemnity,
shroud, no commander, a controlled opponent-owned commander, departed target, replay and
save-load pass. Inventory: `/tmp/fyodor-exile-power-counters-inventory.json`.
Continue Hellkite Courser and remaining keyword gaps.

## Return another permanent sharing an event object's permanent type

Cloudstone Curio is FULL: **27,772 FULL / 4,296 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Thirteen focused scenarios are
included in 216 selected passing regressions; mypy (354 app files), Ruff and whitespace
checks passed. A private, optional nontargeted choice uses current/event LKI permanent
types (110.4), excludes the triggering object by object identity, and returns through the
existing bounce path. Creature/enchantment/land matches, artifact exclusion, controller
restrictions, declining, event/source departure, blinked event as a new object, stale
choices and replay/save-load pass. Inventory:
`/tmp/fyodor-shared-permanent-return-inventory.json`. Continue Astarion's Thirst.

## Conditional, optional second target instruction

Return to Dust is FULL: **27,771 FULL / 4,297 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Nineteen focused scenarios are
included in 398 selected passing regressions; mypy (353 app files), Ruff and whitespace
checks passed. The second target remains distinct and optional at casting, while its exile
is independently optional at resolution and gated by actual main-phase cast history.
Zero targets, departed targets, copies, changed resolution phase, both own main phases,
opponents' turns and pre-payment validation pass with replay/save-load. Inventory:
`/tmp/fyodor-conditional-optional-target-inventory.json`. Continue Cloudstone Curio.

## Searches by multiple targeted players

Scheming Symmetry is FULL: **27,770 FULL / 4,298 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Ten focused scenarios are included
in 101 selected passing regressions; mypy (352 app files), Ruff and whitespace checks passed.
A target-group search expands to each legal target in APNAP order using the existing private
search/top-deck/shuffle path. Tests cover all three player pairs, target order, distinct-target
validation before payment, mandatory unqualified searches, empty libraries, privacy,
Ashiok's controller-only restriction, explicit shuffling, replay/save-load. Inventory:
`/tmp/fyodor-multi-target-search-inventory.json`. Continue Return to Dust.

## Goad-dependent blocking restrictions

Bothersome Quasit is FULL: **27,769 FULL / 4,299 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Seven focused scenarios are
included in 157 selected passing regressions; mypy (351 app files), Ruff and whitespace
checks passed. The subject is compiled without a goad-dependent layer-6 grant: a conditional
blocking rule reads the final goad designation in combat. Tests cover resolved/static goad,
both source timestamps, lost goad, source departure, own/opposing creatures, control changes,
actual blocker-declaration rejection and subsequent acceptance, replay/save-load. The old
review22e refusal assertion now verifies FULL coverage; other goad-dependent layer grants
remain guarded. Inventory: `/tmp/fyodor-goad-blocking-inventory.json`.
Continue Scheming Symmetry's multi-target searches.

## Stack targets filtered by cast origin

Wash Away is FULL: **27,768 FULL / 4,300 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Eight focused scenarios are included
in 142 selected passing regressions; mypy (351 app files), Ruff and whitespace checks passed.
A spell-only selector reads the actual cast-origin payment record; a spell copy was not cast.
Normal cost versus cleave, rejected hand spells before paying, library and command-zone
casts, copied hand spells, flashback's exile replacement, replay/save-load are covered.
The catalog scan also includes the corrected all-zones Planar Nexus CDA. Inventory:
`/tmp/fyodor-stack-cast-origin-inventory.json`. Continue Bothersome Quasit.

## Disjunctive qualified graveyard choices

Overlord of the Balemurk is FULL: **27,767 FULL / 4,301 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Nine focused scenarios are included
in 259 selected passing regressions, plus 124 combined CDA/reanimation regressions. Ruff,
whitespace checks and initial mypy (351 app files) passed. Existing disjunctive card selectors
now accept a hyphenated qualifier and the second article, and optional graveyard choices
can use them. Each branch retains its own restrictions. Tests cover both return kinds,
Avatar/noncreature/opponent exclusions, declining, newly milled cards, attack triggers,
impending entry, replay/save-load. Inventory:
`/tmp/fyodor-disjunctive-reanimation-inventory.json`. Continue Wash Away.

## Every nonbasic land subtype

Planar Nexus is FULL: **27,766 FULL / 4,302 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Eight focused scenarios are included in 124 selected passing regressions covering the CDA
correction and disjunctive reanimation. The initial battlefield-only implementation was
corrected: the subtype CDA now follows the existing all-zones characteristic subtype path.
Typed Gate library search also passes. Final mypy (351 app files), Ruff and whitespace checks passed after this correction. Its characteristic-defining subtype ability adds all current CR 205.3i nonbasic land
types in every zone (604.3a). Hand/graveyard scope, Urza's Tower, opposing Locus counting, basic-type exclusion,
Yavimaya and both Blood Moon timestamps pass with replay/save-load. Inventory:
`/tmp/fyodor-nonbasic-land-types-inventory.json`. Continue Overlord of the Balemurk.

## Optional tap of an entering permanent

Charismatic Conqueror is FULL: **27,765 FULL / 4,303 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Twenty focused scenarios are
included in 232 selected passing regressions; mypy (351 app files), Ruff and whitespace
checks passed. The entering object's controller chooses; the tap is paid only with that
same untapped battlefield object. Tests cover creatures, artifacts and artifact creatures,
three players, entering tapped, changing control, leaving/blinking, already tapped objects,
source departure and replay/save-load. Inventory:
`/tmp/fyodor-optional-event-tap-inventory.json`. Continue Planar Nexus.

## Opponent draw choice and milled-card totals

Combustible Gearhulk is FULL: **27,764 FULL / 4,304 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Thirteen focused scenarios are
included in 104 selected passing regressions; mypy (350 app files), Ruff and whitespace
checks passed. Bound-object sum/max values read current or last-known characteristics.
Mill replacements finish selected card movements before a self-shuffle, and bound mill
references retain snapshots even when shuffling replaces hidden IDs. Opponent choices,
short/empty libraries, split/X mana values, Rest in Peace, Blightsteel, source departure,
draw loss, replay and save-load are covered. Inventory:
`/tmp/fyodor-draw-or-mill-damage-inventory.json`. Continue remaining partial cards.

## Chosen survivors and counter-lifetime restrictions

Promise of Loyalty is FULL: **27,763 FULL / 4,305 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Ten focused scenarios are included
in 163 selected passing regressions; mypy (349 app files), Ruff and whitespace checks passed.
Counter plans now optionally retain a putter per input, including through ordering decisions.
Counter events retain their remaining amount, and while-counter effects remember their starting
batch, so losing the last counter ends that object's effect even if the counter is re-added
before the next intent. Tests cover APNAP, counter and sacrifice prohibitions, replacement
ordering, ownership/control, player/planeswalker attack legality and replay/save-load.
Inventory: `/tmp/fyodor-loyalty-survivors-inventory.json`. Continue Combustible Gearhulk.

## Distinct mana-value reanimation

Agadeem's Awakening is FULL: **27,762 FULL / 4,306 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Twelve focused scenarios are included
in 134 selected regressions; mypy (348 app files), Ruff and whitespace checks passed.
A narrow word-order normalization uses existing target groups with different mana values
and the X ceiling. Tests cover simultaneous entry, duplicate/over-limit rejection before
payment, zero X/zero targets, ownership, departed targets, X-cost creatures and both land
entry choices, with replay/save-load. Inventory:
`/tmp/fyodor-distinct-mana-reanimation-inventory.json`. Continue Promise of Loyalty.

## Named casts across the game

Approach of the Second Sun is FULL: **27,761 FULL / 4,307 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Ten focused scenarios are included
in 219 selected regressions; mypy (348 app files), Ruff and whitespace checks passed.
Actual casts now retain public name counts per player across turns. Copies are not casts;
face-down spells store no printed name. Hand origin, countered prior cast, library casting,
opponent history, copy fallback, seventh-from-top placement, blocked wins and replay/save-load
verified. Inventory: `/tmp/fyodor-named-recast-inventory.json`.
Continue Agadeem's Awakening's distinct mana-value targets.

## Name-sensitive exile loop

Tainted Pact is FULL: **27,760 FULL / 4,308 PARTIAL**, commanders unchanged at
2,949 / 3,501. Exactly one promotion, no FULL losses. Eight initial focused scenarios are
included in 118 selected regressions; a separate ninth privacy scenario also passed.
Mypy (347 app files), Ruff and whitespace checks passed. Loop choices retain seen names
through save/load, including split cards sharing a half; duplicate names stop without an
option to take that card. Empty-library exhaustion causes no draw loss. Inventory:
`/tmp/fyodor-name-exile-loop-inventory.json`. Continue Approach of the Second Sun.

## Variable tap payments

Myr Battlesphere is FULL: **27,759 FULL / 4,309 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Eight focused scenarios are included
in 162 selected passing regressions; mypy (346 app files), Ruff and whitespace checks passed.
Shared paid-X grammar selects untapped permanents, then pays through ordinary cost payment.
Tests cover zero/some/all taps, decline, eligibility, stale atomic payment, a vigilant source
tapping itself without leaving combat, and departed-source damage using LKI. Inventory:
`/tmp/fyodor-tap-x-payments-inventory.json`. Continue Tainted Pact's name-sensitive loop.

## Blink and search entering together

Sword of Hearth and Home is FULL: **27,758 FULL / 4,310 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Eight focused scenarios are included
in 93 selected regressions; mypy (345 app files), Ruff and whitespace checks passed.
Optional blink and failed search are independent. Both found objects enter in one move;
Tireless Tracker sees the land enter with it. Owner/control, token disappearance, target
failure and replay/save-load verified. Inventory:
`/tmp/fyodor-blink-search-together-inventory.json`. Continue Myr Battlesphere's variable tap payment.
Use `/tmp/fyodor-blink-search-together-verified-focused.log` for the clean focused run;
older concurrent focused log was overwritten by an earlier process and is not the final result.

## Proliferate receipts and phasing followup

Ripples of Potential is FULL: **27,757 FULL / 4,311 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Eight focused scenarios are included
in 122 selected event-based regressions; mypy (344 app files), Ruff and whitespace checks
passed. See [RULES_PROLIFERATE_FOLLOWUP.md](RULES_PROLIFERATE_FOLLOWUP.md). Final inventory:
`/tmp/fyodor-proliferate-followup-event-inventory.json`. Continue Sword of Hearth and Home.
The earlier net-counter snapshot implementation was replaced with actual counter event receipts;
use the `event-*` validation logs/inventory, not the earlier intermediate scan.

## Private search and conditional cast

Beseech the Mirror is FULL: **27,756 FULL / 4,312 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Ten focused scenarios are included
in 87 selected passing regressions; mypy (343 app files), Ruff and whitespace checks passed.
See [RULES_CONDITIONAL_SEARCH_CAST.md](RULES_CONDITIONAL_SEARCH_CAST.md). Inventory:
`/tmp/fyodor-conditional-search-cast-inventory.json`. Continue Ripples of Potential.

## Exiled-card copy and cast sequences

Mizzix's Mastery is FULL: **27,755 FULL / 4,313 PARTIAL**, commanders unchanged at
2,949 / 3,501. Exactly one promotion, no FULL losses. Eight focused scenarios are included
in 112 selected regressions; mypy (342 app files), Ruff and whitespace checks passed.
Both normal and overloaded text use the existing copy-card/free-cast primitives. Tests
cover zero/one/all casts, chosen order, card filtering, source self-exile, target departure,
copy cleanup, replay/save-load. Inventory:
`/tmp/fyodor-exiled-card-copy-sequences-inventory.json`. Continue Beseech the Mirror.

## Half-sized token copies

Saw in Half is FULL: **27,754 FULL / 4,314 PARTIAL**, commanders unchanged at
2,949 / 3,501. Exactly one promotion, no FULL losses. Twelve focused scenarios are included
in 128 final selected regressions; mypy (341 app files), Ruff and whitespace checks passed.
See [RULES_HALF_SIZE_COPIES.md](RULES_HALF_SIZE_COPIES.md). Inventory:
`/tmp/fyodor-half-size-copies-inventory.json`. Continue Mizzix's Mastery.

## Hybrid stack selection and copying

Return the Favor and Sister of Silence are FULL: **27,753 FULL / 4,315 PARTIAL**,
commanders unchanged at 2,949 / 3,501. Exactly two promotions, no FULL losses. Ten focused
scenarios are included in 102 final selected regressions; mypy (341 app files), Ruff and
whitespace checks passed. See [RULES_HYBRID_STACK_COPIES.md](RULES_HYBRID_STACK_COPIES.md).
Inventory: `/tmp/fyodor-hybrid-stack-copy-inventory.json`. Continue Saw in Half.

## Conditional targeted paid casting

Conduit of Worlds is FULL: **27,751 FULL / 4,317 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Ten focused scenarios are included
in 126 final selected passing regressions; mypy (341 app files), Ruff and whitespace checks
passed. Prior spells skip the cast, failed/declined casts impose no limit, successful casts
restrict only that player for the turn. Source departure, invalid targets, target departure,
payment failure, expiry, replay/save-load verified. Inventory:
`/tmp/fyodor-conditional-target-cast-inventory.json`. Continue Return the Favor.

## Counter move distribution

Forgotten Ancient is FULL: **27,750 FULL / 4,318 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Eleven focused scenarios passed
(ten plus a separate departure check); nine are included in 105 passing selected regressions.
Mypy (340 app files), Ruff and whitespace checks passed. See
[RULES_COUNTER_MOVE_DISTRIBUTION.md](RULES_COUNTER_MOVE_DISTRIBUTION.md). Inventory:
`/tmp/fyodor-counter-distribution-inventory.json`. Continue Conduit of Worlds.

## Conditional self-copy

Sevinne's Reclamation is FULL: **27,749 FULL / 4,319 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Seven focused scenarios and
81 final selected regressions passed; mypy (339 app files), Ruff and whitespace checks
passed. See [RULES_SELF_SPELL_COPY.md](RULES_SELF_SPELL_COPY.md). Inventory:
`/tmp/fyodor-self-spell-copy-inventory.json`. Continue Forgotten Ancient's counter allocation.

## Public exiled-card choices and replacement wording

Dauthi Voidwalker is FULL: **27,748 FULL / 4,320 PARTIAL**, commanders unchanged
at 2,949 / 3,501. Exactly one promotion, no FULL losses. Nine focused scenarios passed;
the first seven are included in 173 selected passing regressions; mypy (339 app files)
and Ruff passed. Real Oracle fixtures cover three-player ownership, void counters,
choice eligibility, source sacrifice, free casting, land plays, expiry and Rest in Peace's
616.1 ordering choice, with replay/save-load. Inventory:
`/tmp/fyodor-exiled-card-choices-inventory.json`. Continue Sevinne's Reclamation.

## Cycling graveyard permission and replacement

Abandoned Sarcophagus is FULL: **27,747 FULL / 4,321 PARTIAL**; commanders unchanged
at 2,949 / 3,501. Exactly this promotion, with no FULL losses. Eighteen focused scenarios
passed; the prior sixteen are included in 209 selected passing regressions. Mypy (339 app
files), Ruff and whitespace checks passed. See [RULES_CYCLING_GRAVEYARD.md](RULES_CYCLING_GRAVEYARD.md).
Inventory: `/tmp/fyodor-cycling-graveyard-inventory.json`. No full suite or publication.
Next: Dauthi Voidwalker's exile replacement and public exile-card selection.

## Global hand typecycling grants

Homing Sliver is FULL: **27,746 FULL / 4,322 PARTIAL**, commanders 2,949 / 3,501.
Exactly one promotion, no lost FULL cards against expanded cycling. Nine focused scenarios
are included in 119 passing selected regressions; 87 frontend unit tests and build passed;
mypy passed (354 files). Private hand stats and menus use server ability indices and hide
other players’ hands. See [RULES_HAND_TYPECYCLING_GRANTS.md](RULES_HAND_TYPECYCLING_GRANTS.md).
Inventory: `/tmp/fyodor-hand-typecycling-inventory.json`. Continue Abandoned Sarcophagus.

## Expanded cycling costs and typecycling

**Five more cards are FULL**: Street Wraith, Edge of Autumn, Sojourner's Companion,
Fluctuator, and Suppression Field. Verified inventory: **27,745 FULL / 4,323 PARTIAL**;
commanders unchanged at 2,949 FULL / 3,501. Exactly these promotions against the cycling-
prohibition inventory, with no lost FULL cards. See [RULES_EXPANDED_CYCLING.md](RULES_EXPANDED_CYCLING.md).
27 focused scenarios and 316 final selected regressions passed (overlap), with replay/save-load;
84 frontend unit tests, TypeScript/build, Ruff, mypy (354 files), and whitespace checks passed.
Final logs/inventory: `/tmp/fyodor-expanded-cycling-{verified-scenarios.log,final-regressions.log,final-mypy.log,inventory.json}`
and `/tmp/fyodor-expanded-cycling-frontend-{tests,build}.log`.
The obsolete Suppression Field refusal was removed after its loyalty/mana/cycling checks.
No complete suite, commit, push, or deployment. Preserve all earlier work and continue.

Next research: Homing Sliver's global typecycling grant in hands, with private menu/view
support. Related remaining cycling gap: Abandoned Sarcophagus's permissions and replacement.
No implementation begun for either. Hand keyword grants currently work through zone_grants,
but rule stats expose granted abilities only on the battlefield; that privacy-safe UI gap
must be fixed for Homing Sliver and existing Rhet-Tomb Mystic grants.

## Cycling prohibition

**Stabilizer is FULL.** Verified inventory: **27,740 FULL / 4,328 PARTIAL**;
commanders unchanged at 2,949 FULL / 3,501. Exactly Stabilizer was promoted against the
land-play-limit inventory, with no lost FULL cards. Nine focused tests are included in
62 passing selected regressions, with replay/save-load. Ruff and mypy (353 files) passed.
Logs/inventory: `/tmp/fyodor-cycling-prohibitions-{regressions.log,mypy.log,inventory.json}`.
Cycling and typecycling are stopped before costs are paid for every player. Transmute,
ordinary activated abilities, and already-activated cycling abilities are unaffected.
No complete suite, commit, push, or deployment. Continue all remaining card rules.

Next research: non-mana cycling costs (Street Wraith, Edge of Autumn), artifact landcycling
(Sojourner's Companion), and cycling cost reduction (Fluctuator). No implementation begun.
Related remaining gaps: Homing Sliver's hand grants and Abandoned Sarcophagus.

## Land-play restrictions

**Territorial Dispute, Solfatara, Turf Wound, and Pardic Miner are FULL.** Verified inventory:
**27,739 FULL / 4,329 PARTIAL**; commanders unchanged at 2,949 FULL / 3,501. Exactly these
four promotions against the remaining-keyword-grants inventory, with no lost FULL cards.
The extra promotion, Pardic Miner, is now covered by sacrifice/target/expiration gameplay.
11 focused scenarios and 223 selected regressions passed (overlap), with replay/save-load.
Ruff and mypy (353 files) passed. Final logs/inventory:
`/tmp/fyodor-land-play-limits-{final-scenarios.log,regressions.log,mypy.log,inventory.json}`.
Restrictions stop land plays, but permit spells and effects that put lands onto the
battlefield. Solfatara's draw is delayed; Turf Wound draws immediately. The temporary
record uses `spells: false` only for these new land-only restrictions to preserve older
record shapes. No complete suite, commit, push, or deployment. Continue all cards.

In progress: Stabilizer's global cycling prohibition. Initial scenarios cover all three
players, basic landcycling, transmute, other activated abilities, and existing stack objects.
Do not count it before regressions/catalog verification. Preserve all earlier local edits.

## Remaining keyword grants and flanking loss

**Eight more cards are FULL**: Hunter Sliver, Lymph Sliver, Cavalry Master, Teferi's Curse,
Cloak of Invisibility, Shimmer, Riding the Dilu Horse, and Barbed Foliage. Verified inventory:
**27,735 FULL / 4,333 PARTIAL**; commanders remain **2,949 FULL / 3,501**. Exactly these
promotions against the keyword-denial inventory, with no lost FULL cards. See
[RULES_REMAINING_KEYWORD_GRANTS.md](RULES_REMAINING_KEYWORD_GRANTS.md).
Final validation: **29 focused scenarios and 155 selected regressions passed** (overlap),
with replay/save-load; earlier selected sets also passed 244 and 185 tests before the last
flanking correction. Ruff and mypy (353 files) passed. Final logs/inventory:
`/tmp/fyodor-remaining-keyword-grants-final-{verified-scenarios.log,regressions.log,mypy.log,inventory.json}`.
The extra catalog promotion was Barbed Foliage. New combat tests exposed and fixed loss
of flanking instances; derived `Characteristics.flanking_count` tracks surviving instances
in timestamp order, so a later Agility adds one, without restoring older lost instances.
The obsolete Cavalry Master refusal was updated. No complete suite, commit, push, or
deployment. Preserve all earlier changes and continue all-card automation.

Next in progress: global and temporary land-play restrictions (Territorial Dispute,
Solfatara, Turf Wound). Oracle fixtures and tests are prepared; implementation not begun.
Solfatara's draw is delayed until the next upkeep, while Turf Wound draws immediately.

## Fixed-recipient keyword prohibition

**Arcane Lighthouse is FULL.** Verified inventory: **27,727 FULL / 4,341 PARTIAL**;
commanders unchanged at 2,949 FULL / 3,501. Exactly Lighthouse was promoted against the
corrected hexproof-targeting inventory, with no lost FULL cards. See
[RULES_KEYWORD_DENIALS.md](RULES_KEYWORD_DENIALS.md).
12 focused tests (including two isolated layer units) are included in **177 passing
selected regressions**. Gameplay cases check replay/save-load; units check serialization.
Ruff and mypy (352 files) passed. Logs/inventory:
`/tmp/fyodor-keyword-denials-{regressions.log,mypy.log,inventory.json}`.
`ContinuousEffect.blocked_keywords` defaults empty for old saves. The map captures
prohibited resolved grants per recipient so they cannot appear after the prohibition ends;
static grants and keyword counters resume normally. No complete suite, commit, push, or
deployment. Keep continuing all remaining cards.

In progress: the seven cards in [RULES_REMAINING_KEYWORD_GRANTS.md](RULES_REMAINING_KEYWORD_GRANTS.md).
Implementation and gameplay tests are written, but catalog promotion is NOT verified yet.
New files: `app/rules/absorb.py`, `tests/test_rules_remaining_keyword_grants.py`, and its
Oracle fixture. Changes also cover static phasing, individual flanking grants, indefinite
pump/grants, and all-land-type entry choices (public “Chosen land type”). Tests/scans:
`/tmp/fyodor-remaining-keyword-grants-{regressions.log,extra-regressions.log,mypy.log,inventory.json}`.
Baseline remains 27,727 FULL / 4,341 PARTIAL until the inventory is compared. Continue work;
do not stop after this batch. Preserve all earlier edits.

## Targeting through hexproof

**Detection Tower, Nowhere to Run, Glaring Spotlight, and Kaya, Bane of the Dead are FULL.**
Verified inventory: **27,726 FULL / 4,342 PARTIAL**; commanders remain 2,949 FULL / 3,501.
Exactly these four promotions against the self-spending inventory, with no FULL losses.
See [RULES_HEXPROOF_TARGETING.md](RULES_HEXPROOF_TARGETING.md).
41 focused scenarios, 239 initial selected regressions, and 156 selected regressions after
narrowing the template passed (overlap), with replay/save-load. Ruff and mypy (351 files) passed.
The first scan caught broad-regex interference with 302 unrelated until-end-of-turn cards;
the final regex is restricted to the actual targeting wording and four explicit coverage
regressions protect that boundary. The corrected inventory restores every lost card.
Final logs/inventory: `/tmp/fyodor-hexproof-targeting-fixed-{scenarios.log,regressions.log,inventory.json}`;
mypy `/tmp/fyodor-hexproof-targeting-mypy.log`. The earlier unqualified inventory file records
the rejected intermediate result and must not be used as baseline.
No complete suite, commit, push, or deployment. Continue all-card work.

In progress: Arcane Lighthouse's fixed-recipient keyword prohibition.

## Source-specific ability spending

**Manascape Refractor and Sharkey, Tyrant of the Shire are FULL.** Verified inventory:
**27,722 FULL / 4,346 PARTIAL**, commanders **2,949 FULL / 3,501**. Exactly these two
promotions against the bound-choice inventory, with no FULL losses. See
[RULES_SELF_ABILITY_SPENDING.md](RULES_SELF_ABILITY_SPENDING.md).
9 focused scenarios are included in 73 selected passing regressions, with replay/save-load.
Ruff and mypy (350 files) passed. Logs/inventory:
`/tmp/fyodor-self-ability-spending-{regressions.log,mypy.log,inventory.json}`.
No complete suite, commit, push, or deployment. Continue all remaining cards.

In progress: targeting as though hexproof were absent (Detection Tower, Nowhere to Run,
Glaring Spotlight, Kaya). Official rulings saved in `research/hexproof_targeting_rulings.json`.
Arcane Lighthouse is related but requires a separate characteristic-changing effect.

## Bound keyword-choice subjects

**Hungering Puppetbeast and Hunter's Axe are FULL.** Verified inventory: **27,720 FULL /
4,348 PARTIAL**, commanders unchanged at 2,948 FULL / 3,501. Exactly these two promotions
against the nonsacrificed-departure inventory, with no FULL losses. See
[RULES_BOUND_KEYWORD_CHOICES.md](RULES_BOUND_KEYWORD_CHOICES.md).
14 focused tests and 111 selected regressions passed (overlap), with replay/save-load.
Ruff and mypy (350 files) passed. Logs/inventory:
`/tmp/fyodor-bound-choices-{scenarios.log,regressions.log,mypy.log,inventory.json}`.
The normal pronoun binder resolves the outer subject; its choice alternatives inherit
that reference when executed. No complete suite, commit, push, or deployment. Continue.

Next in progress: source-specific ability mana spending (Manascape Refractor and Sharkey).

## Nonsacrificed artifact deaths

**Urza's Miter is FULL.** Verified inventory: **27,718 FULL / 4,350 PARTIAL**;
commanders remain 2,948 FULL / 3,501. Exactly Miter was promoted against the ability-controller
inventory, with no FULL losses. See [RULES_NONSACRIFICED_DEPARTURES.md](RULES_NONSACRIFICED_DEPARTURES.md).
18 focused scenarios and 248 selected regressions passed (overlap), with replay/save-load.
Ruff and mypy (350 files) passed. Logs/inventory:
`/tmp/fyodor-nonsacrificed-{final-scenarios.log,regressions.log,mypy.log,inventory.json}`.
`TriggerEvent.sacrificed` defaults to unknown and captures a specific departure's action;
unsafe nondeparture/aggregate references stay manual. No complete suite, commit, push,
or deployment. The all-card task continues.

In progress: source-bound keyword choices on Hungering Puppetbeast and Hunter's Axe.

## Targeted ability controller payments

**Ayesha Tanaka is FULL.** Verified inventory: **27,717 FULL / 4,351 PARTIAL**;
commanders **2,948 FULL / 3,501**. Exactly Ayesha was promoted against the banding-choice
inventory, with no FULL losses. See [RULES_ABILITY_CONTROLLER_PAYMENTS.md](RULES_ABILITY_CONTROLLER_PAYMENTS.md).
12 focused scenarios and 185 selected regressions passed (overlap), with replay/save-load.
Ruff and mypy (350 files) passed. Logs and inventory:
`/tmp/fyodor-ability-controller-{final-scenarios.log,regressions.log,mypy.log,inventory.json}`.
No complete suite, commit, push, or deployment. Preserve all earlier work and continue.

In progress: Urza's Miter's nonsacrificed-death condition.

## Banding resolution choices

**Urza's Avenger and Nature's Blessing are FULL.** Verified inventory: **27,716 FULL /
4,352 PARTIAL**, commanders unchanged at 2,947 FULL / 3,501. Exactly these two promotions
against the bandmate inventory, with no lost FULL cards. See
[RULES_BANDING_CHOICES.md](RULES_BANDING_CHOICES.md).

Validation: 15 focused scenarios and 183 selected regressions passed (overlap), with
replay/save-load. Ruff and mypy (350 files) passed. Logs/inventory:
`/tmp/fyodor-banding-choices-{final-scenarios.log,regressions.log,mypy.log,inventory.json}`.
The shared choice continuation handles counter replacement decisions and excludes
prohibited counter options. No complete suite, commit, push, or deployment.

In progress: Ayesha Tanaka's ability-controller payment clause. Keep continuing all cards.

## Bandmate references and the Wall rider

**Icatian Skirmishers, Urza's Engine, Camel, and Battering Ram are FULL.** Verified
inventory: **27,714 FULL / 4,354 PARTIAL** of 32,068 Commander-legal cards; commanders
remain 2,947 FULL / 3,501. Compared with the qualified-banding inventory, exactly these
four cards were promoted and no FULL cards were lost. The all-card task continues.

See [RULES_BANDMATE_REFERENCES.md](RULES_BANDMATE_REFERENCES.md). The 32 focused scenarios
and 370 selected regressions pass with replay/save-load. Ruff and mypy (350 files) passed. Inventory and logs:
`/tmp/fyodor-bandmate-references-{inventory.json,scenarios.log,regressions.log,mypy.log}`.
The obsolete Battering Ram refusal was removed; unrelated refusals remain.
No complete suite, commit, push, or deployment. Preserve earlier local work.

Next in progress: resolution choices on Urza's Avenger and Nature's Blessing.

## Qualified banding: “bands with other”

**Eight more cards are FULL**: Tolaria, Cathedral of Serra, Adventurers' Guildhouse,
Mountain Stronghold, Unholy Citadel, Seafarer's Quay, Master of the Hunt, and Shelkin Brownie.
Verified inventory: **27,710 FULL / 4,358 PARTIAL** of 32,068 Commander-legal cards;
commanders remain **2,947 FULL / 3,501**. Comparing qualified- and ordinary-banding
inventories found exactly these promotions and no lost FULL support. Keep continuing.

Qualified forms retain their quality as independent keyword keys. Band validation and
damage assignment use matching creatures and require the second matching creature for
assignment control. Layer-6 grants/loss use the proper timestamps, including removing all
qualified forms and selectively restoring a later grant. The frontend understands these
eligible groups. No additional state fields. See
[RULES_BANDS_WITH_OTHER.md](RULES_BANDS_WITH_OTHER.md).

Validation: **23 focused scenarios and 433 selected regression tests passed** (overlap),
with replay/save-load; **81 frontend unit tests and both banding browser E2Es passed**.
Build/TypeScript, Ruff, mypy (350 files), and whitespace checks passed. Logs:
`/tmp/fyodor-bands-with-other-final-{scenarios,regressions}.log`,
`/tmp/fyodor-bands-with-other-{browser,mypy}.log`,
`/tmp/fyodor-bands-with-other-frontend-{build,tests}.log`; inventory
`/tmp/fyodor-bands-with-other-inventory.json`. The Cathedral browser fixture increases the
importer count to 175 and its nonbasic-land search expectation was updated.
No complete suite, commit, push, or deployment. Preserve all earlier local changes.

Next research: bandmate-specific references (Icatian Skirmishers, Urza's Engine, Camel),
including source departure and last known membership. Official mirrored rulings are saved
in `docs/research/bandmate_references_rulings.json`. Battering Ram's remaining Wall rider
also needs support. This research is now implemented and verified in the newer checkpoint above.

## Ordinary banding: combat rules and player controls

**30 more cards are FULL**: 20 intrinsic banding creatures and 10 grant/token cards
listed in [RULES_BANDING.md](RULES_BANDING.md). Verified inventory:
**27,702 FULL / 4,366 PARTIAL** of 32,068 Commander-legal cards;
commanders are **2,947 FULL / 3,501**. Comparing banding and base-PT inventories found
exactly these 30 promotions and no lost FULL support. The user's all-card task continues.

`banding.py` validates attacking bands, expands blocks, and changes the combat-damage
chooser. Bands persist despite lost banding, and members leave on removal from combat.
`DeclareAttackers.bands` and `RulesState.attacking_bands` default empty for compatibility;
state stores object IDs, views publish current battlefield card IDs. Frontend controls
validate groups and the HUD shows bands across reconnects. Ordinary keyword/static/
Aura/temporary/token grant paths accept banding.

Validation: **62 focused tests, 286 and 279 selected regression tests passed** (overlap),
with replay/save-load. **81 frontend unit tests and one browser E2E passed**, alongside
TypeScript/build, Ruff, mypy (350 files), and whitespace checks. Logs:
`/tmp/fyodor-banding-final-{scenarios,regressions}.log`,
`/tmp/fyodor-banding-extra-regressions.log`, `/tmp/fyodor-banding-browser.log`,
`/tmp/fyodor-banding-frontend-{build,tests,typecheck}.log`, `/tmp/fyodor-banding-mypy.log`;
inventory `/tmp/fyodor-banding-inventory.json`. System Chromium was used for browser tests
(`PW_CHROMIUM=/usr/bin/chromium`). Two browser fixture cards increased the importer
fixture count to 174; obsolete banding refusal assertions were updated.
No complete backend suite, commit, push, or deployment. Preserve all earlier local edits.

Next family under research: **“bands with other”** (five legendary lands, Master of the
Hunt, Shelkin Brownie, Tolaria). Then bandmate-specific references (Icatian Skirmishers,
Urza's Engine, Camel). Their unsupported abilities still keep those cards PARTIAL.

## Either base power or base toughness

**Sword of the Squeak and Angelic Aberration** are FULL. Verified inventory:
**27,672 FULL / 4,396 PARTIAL** of 32,068 Commander-legal cards; commanders remain
2,946 FULL / 3,501. The base-PT inventory promotes exactly these two cards against
sacrifice-count-sequences inventory, with no lost FULL support. Continue all-card work.

The selector reads either derived base stat once per creature. Counters/modifying effects
are ignored, setting effects are included. The sacrifice-count sequence reader also
supports ordinary token creation. No new state fields. See
[RULES_BASE_POWER_OR_TOUGHNESS.md](RULES_BASE_POWER_OR_TOUGHNESS.md).

Validation: **14 focused scenarios and 213 selected regression tests passed** (overlap),
with replay/save-load. Ruff, mypy (349 files), and whitespace checks passed. Logs and
inventory `/tmp/fyodor-base-pt-{final-scenarios,regressions,mypy}.log` and
`/tmp/fyodor-base-pt-inventory.json`. No complete suite, commit, push, or deployment.
Next research: banding, including attacker bands, shared blocking, combat damage assignment,
and an interface for declaring bands. Do not mark banding FULL before all these work.

## Counted resolution-sacrifice sequences

**Pitiless Carnage, Malevolent Witchkite, and Lich-Knights' Conquest** are FULL.
Verified inventory: **27,670 FULL / 4,398 PARTIAL** of 32,068 Commander-legal cards;
commanders remain 2,946 FULL / 3,501. The sacrifice-count-sequences inventory promotes
exactly these three cards against sacrificed-kind inventory, with no lost FULL support.
Continue all-card work.

Explicit-controller and mixed-kind sacrifice selectors reuse existing choices; a narrow
sequence reader binds the simultaneous sacrifices for the following draw or return count.
Conquest chooses returns afterward. No new state fields. See
[RULES_SACRIFICE_COUNT_SEQUENCES.md](RULES_SACRIFICE_COUNT_SEQUENCES.md).

Validation: **22 focused scenarios and 366 selected regression tests passed** (overlap),
with replay/save-load; Ruff, mypy (349 files), and whitespace checks passed. Logs:
`/tmp/fyodor-sacrifice-count-sequences-{scenarios,regressions,mypy}.log` and inventory
`/tmp/fyodor-sacrifice-count-sequences-inventory.json`. No complete suite, commit, push,
or deployment. Next: base-power-or-toughness filters for Sword of the Squeak and Angelic
Aberration; real fixtures and tests are prepared, coverage still fails before implementation.

## Creature types of sacrificed activation payments

**Boneyard Desecrator and Thallid Omnivore** are FULL. Verified inventory:
**27,667 FULL / 4,401 PARTIAL** of 32,068 Commander-legal cards; commanders remain
2,946 FULL / 3,501. The sacrificed-kind inventory promotes exactly these two cards
against attacking-opponents inventory, with no lost FULL support. Keep continuing.

The new condition reads this stack object's sacrifice payment and its existing LKI
snapshots. The guard requires an actual sacrifice cost, excluding resolution sacrifices
and distinct alternative-cost semantics. No new state fields. See
[RULES_SACRIFICED_KIND.md](RULES_SACRIFICED_KIND.md).

Validation: **15 focused scenarios and 453 selected regression tests passed** (overlap),
with replay/save-load. Ruff, mypy (349 files), and whitespace checks passed. Logs:
`/tmp/fyodor-sacrificed-kind-final-scenarios.log`, `/tmp/fyodor-sacrificed-kind-regressions.log`,
`/tmp/fyodor-sacrificed-kind-mypy.log`; inventory `/tmp/fyodor-sacrificed-kind-inventory.json`.
No complete suite, commit, push, or deployment. Next: counting optional resolution
sacrifices (Pitiless Carnage, Malevolent Witchkite, Lich-Knights' Conquest); fixtures and
failing coverage tests prepared.

## Creatures attacking opponents and their planeswalkers

**Roar of Resistance** is FULL. Verified inventory: **27,665 FULL / 4,403 PARTIAL**
of 32,068 Commander-legal cards; commanders remain 2,946 FULL / 3,501. Catalog comparison
with the equal-PT checkpoint found exactly this promotion and no lost FULL support.
Continue all-card work.

The selector supports “attacking your opponents and/or planeswalkers they control,”
using the defending player or planeswalker's current controller. It includes creatures
controlled by other players. No new state fields. See
[RULES_ATTACKING_OPPONENTS.md](RULES_ATTACKING_OPPONENTS.md).

Validation: **6 focused scenarios and 211 selected regression tests passed** (overlap),
with replay/save-load; Ruff, mypy (349 files), and whitespace checks passed. Logs and
inventory `/tmp/fyodor-attacking-opponents-{scenarios,regressions,mypy}.log` and
`/tmp/fyodor-attacking-opponents-inventory.json`. No complete suite, commit, push, or deploy.
Next: conditions on the creature sacrificed as an activation cost (Thallid Omnivore,
Boneyard Desecrator). Real fixtures and failing coverage tests are prepared.

## Equal power/toughness trigger filters

**Symmetry Matrix and Master Symmetrist** are FULL. Verified inventory:
**27,664 FULL / 4,404 PARTIAL** of 32,068 Commander-legal cards; commanders remain
2,946 FULL / 3,501. Comparing equal-PT and shared-unless inventory found exactly
these two promotions and no lost FULL support. Continue the user's all-card task.

One selector suffix checks current derived power against toughness. Existing event
snapshots and trigger handling determine eligibility at the event; it is not rechecked
on resolution. No new state fields. See
[RULES_EQUAL_POWER_TOUGHNESS.md](RULES_EQUAL_POWER_TOUGHNESS.md).

Validation: **20 focused scenarios and 276 selected regression tests passed** (overlap),
with replay/save-load. Ruff, mypy (349 files), and whitespace checks passed. Logs:
`/tmp/fyodor-equal-pt-final-scenarios.log`, `/tmp/fyodor-equal-pt-regressions.log`,
`/tmp/fyodor-equal-pt-mypy.log`; inventory `/tmp/fyodor-equal-pt-inventory.json`.
No complete suite, commit, push, or deploy. Next: Roar of Resistance's selector for
creatures attacking opponents and/or their planeswalkers; implementation/testing in progress.

## Shared “unless any player pays” effects

**Rhystic Tutor, Soul Strings, Icy Prison, Wild Might, Rhystic Shield, and Nakaya Shade**
are FULL. Verified inventory: **27,662 FULL / 4,406 PARTIAL** of 32,068 Commander-legal
cards; commanders remain 2,946 FULL / 3,501. Comparing shared-unless with shared-damage
inventory found exactly these six promotions and no lost FULL support. Keep going on the
user's all-card request.

Shared mana/life costs reuse `each_may` and existing optional payments with a verdict;
flat conditional continuations retain normal pronoun/target binding. Sized costs use cast X;
leading Unless gates the whole tutor. No new state fields. See
[RULES_SHARED_UNLESS_PAYMENTS.md](RULES_SHARED_UNLESS_PAYMENTS.md).

Validation: **27 focused scenarios and 661 selected regression tests passed** (overlap),
with replay/save-load, plus Ruff, mypy (349 files), and whitespace checks. Logs:
`/tmp/fyodor-shared-unless-final-{scenarios,regressions}.log`,
`/tmp/fyodor-shared-unless-mypy.log`; inventory `/tmp/fyodor-shared-unless-inventory.json`.
No complete backend suite, commit, push, or deployment. Next family: equal power/toughness
filters for Symmetry Matrix and Master Symmetrist; coverage tests currently fail as expected.

## Shared optional damage choices

**Browbeat, Book Burning, Breaking Point, Vexing Devil, and Longhorn Firebeast** are FULL.
Verified inventory: **27,656 FULL / 4,412 PARTIAL** of 32,068 Commander-legal cards;
commanders remain 2,946 FULL / 3,501. Comparing the shared-damage inventory with the
variable-counter final inventory found exactly these five promotions and no lost FULL support.
Continue the user's all-card task; this is a checkpoint, not completion.

`shared_damage.py` asks every eligible player in APNAP order, then applies the accepted
damage together through ordinary damage primitives. Conditional continuations check the
choices, including prevented damage. Decisions use existing serializable contexts and do
not create a mana-payment window. See [RULES_SHARED_DAMAGE_CHOICES.md](RULES_SHARED_DAMAGE_CHOICES.md).

Validation: **26 focused scenarios and 211 selected regression tests passed** (overlap),
with replay and save/load; Ruff, mypy (349 files), and whitespace checks passed. Logs and
inventory: `/tmp/fyodor-shared-damage-{scenarios,regressions,mypy}.log`,
`/tmp/fyodor-shared-damage-inventory.json`. No complete suite, commit, push, or deploy.
Next work: shared “unless any player pays” effects; official rulings are recorded in
`docs/research/shared_unless_payments_rulings.json`.

## Variable counter costs, named mana costs, and payment ordering

Seven more cards are FULL: **The Astonishing Ant-Man, Geistflame Reservoir, Simic Manipulator,
Ooze Flux, Rasputin, the Oneiromancer, Loot, the Pathfinder, and The Filigree Sylex**.
Verified inventory: **27,651 FULL / 4,417 PARTIAL** of 32,068 Commander-legal cards;
commanders are **2,946 FULL / 3,501**. The user still requires all partial cards completed;
do not stop merely because this batch passed.

`/tmp/fyodor-before-variable-counters-inventory.json` was reconstructed in an isolated
source copy after the execution environment reconnected (old /tmp logs were gone). It
reproduces the prior 27,644 FULL / 4,424 PARTIAL checkpoint. Comparing it with
`/tmp/fyodor-variable-counters-final-inventory.json` found exactly these seven promotions
and no lost FULL support. The scratch copy is `/tmp/fyodor-before-variable-counters`.

Counter-removal costs reuse announced X, with zero permitted for “any number” and a
one-counter minimum for “one or more.” Resolution reads the payment, not the current source
counters. Costs among permanents accept the common number vocabulary; counters on a source
may be removed before that source is sacrificed. Named mana costs normalize only against the
actual card name. Recognized mana abilities now enforce and record ordinary activation limits,
including Loot's exhaust ability; its independent limits and new-object reset are tested.
No new GameState fields. See [RULES_VARIABLE_COUNTER_COSTS.md](RULES_VARIABLE_COUNTER_COSTS.md).

Validation: **30 focused scenarios and 494 selected regression tests passed** (overlaps),
with replay/save-load checks. Ruff, mypy (348 app/tools files), and whitespace checks passed.
Logs: `/tmp/fyodor-variable-counters-final-scenarios.log`,
`/tmp/fyodor-variable-counters-final-regressions.log`, `/tmp/fyodor-variable-counters-final-mypy.log`.
No complete backend suite, commit, push, or deployment performed. Preserve earlier local edits.

Next family under research: shared optional payments (“unless any player pays” and
“any player may have [source] deal damage”). Confirm multiplayer payment timing before coding.

## Repeated populate and references to created tokens

**Full Flowering and Determined Iteration** are FULL. Verified inventory:
**27,644 FULL / 4,424 PARTIAL** of 32,068 Commander-legal cards; commanders remain
2,943 FULL / 3,501. `/tmp/fyodor-populate-sequences-inventory.json` compared with the
named-control inventory found exactly these two promotions and no lost FULL support.

Populate repetitions reuse `repeat`, choosing and creating independently each time. Populate
records its created tokens, retains the binding when becoming `token_copy`, and records an
empty binding when no creature tokens exist. The created-token wording binds to these tokens
for haste and delayed sacrifice, including after token doubling. No new state fields.
See [RULES_POPULATE_SEQUENCES.md](RULES_POPULATE_SEQUENCES.md).

Validation: **11 focused scenarios and 282 selected regression tests passed** (overlaps),
with replay/save-load checks. Coverage includes X=0, new tokens becoming later choices,
replacement effects per repetition, no eligible tokens, paused choices, source departure,
token doublers, and delayed sacrifice. The former Full Flowering refusal assertion was
updated; unrelated refusals remain. Ruff, mypy (348 app/tools files), and whitespace checks
passed. Logs: `/tmp/fyodor-populate-sequences-verified.log`,
`/tmp/fyodor-populate-sequences-verified-regressions.log`, `/tmp/fyodor-populate-sequences-mypy.log`.
No complete backend suite, commit, push, or deployment performed. Continue all-card work.

The subsequent variable-counter batch is recorded above. Preserve all existing local changes.

## Named control recipients and unblocked attacker batches

Six more cards are FULL: **Coveted Jewel, Drooling Ogre, Fractured Loyalty, Crag Saurian,
Discerning Financier, and Goblin Festival**. Verified inventory: **27,642 FULL / 4,426 PARTIAL**
of 32,068 Commander-legal cards; commanders remain 2,943 FULL / 3,501. Comparing
`/tmp/fyodor-named-control-choices-inventory.json` with the optional-duration inventory found
exactly these six promotions and no lost FULL support. Continue the user's all-card request.

Control recipients now share the existing player-antecedent binder with other player actions,
including ambiguity refusal. Unbound event-player recipients fail validation. Unblocked
creature batches reuse aggregate triggers and capture the attacking opponent. A shared-subject
draw/control sentence is split before pronoun binding. “Choose another player” and “choose one
of your opponents” reuse the opponent choice in supported free-for-all Commander games.
See [RULES_NAMED_CONTROL_RECIPIENTS.md](RULES_NAMED_CONTROL_RECIPIENTS.md).

Validation: **20 focused scenarios and 443 selected regression tests passed** (overlaps),
including replay/save-load, three-player choices/combat, changed source objects, controller
changes, targeting and damage triggers, and both coin outcomes. Ruff, mypy (348 app/tools
source files), and whitespace checks passed. Logs: `/tmp/fyodor-named-control-choices-verified.log`,
`/tmp/fyodor-named-control-final-verified-regressions.log`, `/tmp/fyodor-named-control-final-mypy.log`.
No complete backend suite, commit, push, or deployment performed. Preserve all earlier edits.

The following populate batch is recorded above.

## Optional actions with scoped durations

**Orcish Squatters** is now FULL. Inventory: **27,636 FULL / 4,432 PARTIAL** of 32,068
Commander-legal cards; commanders remain 2,943 FULL / 3,501. Comparing
`/tmp/fyodor-optional-duration-inventory.json` with the preceding top-borrow inventory
found exactly this promotion and no lost FULL support. All-card automation remains unfinished.

The optional-action grammar accepts a complete, nonempty duration scope around an otherwise
supported action. The marker changes the continuous effect's duration, not whether the action
was chosen. Original duration metadata remains intact. See
[RULES_OPTIONAL_DURATION_ACTIONS.md](RULES_OPTIONAL_DURATION_ACTIONS.md).

Validation: **8 focused gameplay scenarios and 227 selected regression tests passed**
(overlaps), covering accept/decline, normal versus suppressed combat damage, persistence
across turns, source departure/control loss, new source objects, and invalidated targets.
Replay/save-load checks passed. Ruff, mypy (333 app source files), and whitespace checks passed.
Logs: `/tmp/fyodor-optional-duration-final-focus2.log`,
`/tmp/fyodor-optional-duration-final-regressions.log`,
`/tmp/fyodor-optional-duration-final-mypy.log`. Combined verification of all five new batches: **81 gameplay scenarios passed**, including
replay/save-load (`/tmp/fyodor-combined-new-card-batches.log`). These batches promoted
14 cards total from 27,622 FULL / 4,446 PARTIAL to the current inventory.
No complete backend suite, commit, push, or deployment performed. Preserve all previous
edits and imported collection work.

## Activated abilities borrowed from the public library top

**Conspicuous Snoop and Skill Borrower** are now FULL. Verified inventory:
**27,635 FULL / 4,433 PARTIAL** of 32,068 Commander-legal cards; commanders remain
2,943 FULL / 3,501. Comparing `/tmp/fyodor-top-borrow-final-inventory.json` with the
preceding among-permissions inventory found exactly these two promotions and no
lost FULL support. The all-card completion request remains outstanding.

Public-top grants reuse the existing borrowed-ability machinery, re-evaluating the current
top card, its qualifying types, and the borrower's controller. Stable ability indices reject
stale activations after a new object becomes the lender. Linked/manual loans retain their
fallback; defined activation X no longer prices a manual linked loan from unrelated records.
See [RULES_TOP_BORROWED_ABILITIES.md](RULES_TOP_BORROWED_ABILITIES.md).

Validation: 15 focused scenarios and 316 selected regression tests passed (overlaps),
including replay/save-load, public information, changing tops/controllers, summoning sickness,
Snoop casting, borrowed mana, and borrower-relative counters. Ruff, mypy (348 files), and
whitespace checks passed. Logs: `/tmp/fyodor-top-borrow-final-scenarios.log`,
`/tmp/fyodor-top-borrow-regressions.log`, `/tmp/fyodor-top-borrow-mypy.log`.
No complete backend suite, commit, push, or deployment performed. Preserve earlier edits.

## Typed and limited casting permissions among exiled cards

Four more cards are FULL: **Laughing Jasper Flint, Chandra, Hope's Beacon, Stolen Strategy,
and Serpent's Soul-Jar**. Current inventory: **27,633 FULL / 4,435 PARTIAL** of 32,068
Commander-legal cards; commanders are 2,943 FULL / 3,501. Comparing
`/tmp/fyodor-among-permissions-inventory.json` against
`/tmp/fyodor-defined-x-final-inventory.json` found exactly these four promotions and no
lost FULL support. The user's all-card completion request remains outstanding.

`permissions.AMONG_GRANT` now accepts durations, singular qualified spells, and existing
any-color/any-type spending modifiers. It reuses object-bound permission data, filters,
shared cast limits, expiry, and linked-card binding. Spell-only grants never grant land
plays. Chandra's five cards share one instant/sorcery cast through the end of the next turn.
Soul-Jar's separate paid activations have independent one-creature-cast limits.
See [RULES_AMONG_CAST_PERMISSIONS.md](RULES_AMONG_CAST_PERMISSIONS.md).

Validation: **16 focused gameplay scenarios passed**, including Soul-Jar's unexpected
catalog promotion, actual Elf deaths, and two paid activations. **294 selected permission
regression tests passed** (overlaps the focused suite before the added Soul-Jar case).
Replay/save-load, Ruff, mypy (348 source files), and diff whitespace checks passed. Logs:
`/tmp/fyodor-among-permissions-verified.log`, `/tmp/fyodor-among-permissions-regressions.log`,
`/tmp/fyodor-among-permissions-mypy.log`. No complete backend suite, commit, push, or
 deployment performed. Preserve all earlier local edits.

## Text-defined activation X

Four more cards are FULL: **Prototype Portal, Soul Foundry, Elite Arcanist, and Voodoo Doll**.
Current inventory: **27,629 FULL / 4,439 PARTIAL** of 32,068 Commander-legal cards;
commanders remain 2,942 FULL / 3,501. Comparing
`/tmp/fyodor-defined-x-final-inventory.json` against `/tmp/fyodor-shortfall-final-inventory.json`
found exactly these four promotions and no lost FULL support. The user's all-card objective
remains outstanding; continue remaining shared families instead of treating this batch as done.

`defined_activation_x` recognizes cost-only X defined by linked exiled-card mana values
or source counters. It determines the cost before activation, rejects conflicting client X,
uses actual costs in hints, and retains `{X}` for restricted mana. Multiple linked cards
sum their mana values (607.3); effects that reference “the” card already copy each one.
Generic cost reductions apply after substituting X. Bare effect X and ambiguous opponent/
card selection remain unsupported by this helper. No new GameState fields.
See [RULES_DEFINED_ACTIVATION_X.md](RULES_DEFINED_ACTIVATION_X.md).

Validation: **19 focused scenarios and 377 selected regression tests passed** (overlaps),
covering linked copies, multiple imprints, zero costs, client validation, source/card zone
changes, Elite's casting, Zirda, Rosheen's restricted mana, and Doll's other abilities.
Replay and save/load checks passed. Ruff, mypy (348 source files), and diff whitespace
checks passed. Logs: `/tmp/fyodor-defined-x-final-scenarios.log`,
`/tmp/fyodor-defined-x-regressions.log`, `/tmp/fyodor-defined-x-mypy.log`.
No complete backend suite, commit, push, or deployment performed for this batch.
Preserve earlier local changes, including the offline player collections.

## Hand/draw shortfalls and replacement sequence repair

Three more cards are FULL: **Tales of the Ancestors, Skull Raid, and Balance of Power**.
Current inventory: **27,625 FULL / 4,443 PARTIAL** of 32,068 Commander-legal cards;
possible commanders remain 2,942 FULL / 3,501. Comparing
`/tmp/fyodor-shortfall-final-inventory.json` against `/tmp/fyodor-optional-tap-inventory.json`
found exactly those three promotions and **no lost FULL support**. The user explicitly
requires continuing until every partial card is done; that objective remains outstanding.

Shortfall draws use public hand counts at resolution. Tales captures each player's
shortfall before any draw/replacement can change another count. Skull Raid uses the
existing actual-discard binding rather than graveyard size. Foretell is preserved.
Tests exposed and fixed an existing draw engine bug: a doubler followed by replacement
instruction bodies ran only the first body. The planner now retains pending raw draw
events and previously applied replacement IDs, completes each body, then replans the
next draw against live state (121.6b, 614.5, 614.11a). `draw_pending` continuations use
existing saved resolution data; no new GameState model fields were added.
See [RULES_HAND_SHORTFALL_AND_DRAW_SEQUENCES.md](RULES_HAND_SHORTFALL_AND_DRAW_SEQUENCES.md).

Validation: **23 focused scenarios passed**, including three-player snapshots, private
discard choices, Obstinate Baloth's discard replacement, foretell, both Archive/Blood
Scrivener orders, and replay/save-load through paused Archive/Underrealm Lich sequences.
**286 selected replacement, draw, foretell, and discard regression tests passed**
(overlaps the focused set). Ruff, mypy (347 source files), and diff whitespace checks
passed. Logs: `/tmp/fyodor-shortfall-focus-final.log`,
`/tmp/fyodor-shortfall-regressions.log`, `/tmp/fyodor-shortfall-mypy.log`.
No complete backend suite, commit, push, or deployment was performed for this batch.
Preserve all earlier local changes.

## Independently optional tap/untap sequences

Four further cards are FULL: **Hidden Strings, Toils of Night and Day, Vedalken Anatomist,
and Telekinetic Bonds**. Current inventory: **27,622 FULL / 4,446 PARTIAL** of 32,068
Commander-legal cards; possible commanders remain 2,942 FULL / 3,501. Compared with
`/tmp/fyodor-cost-groups-final-inventory.json`,
`/tmp/fyodor-optional-tap-inventory.json` contains exactly these four promotions and
no lost FULL cards. Across the two new batches, nine cards became FULL. **The request
to finish every partial card remains outstanding.**

The tap/untap parser now supports independently optional two-target sequences and
references to an earlier target. Both targets are chosen before resolution; the second
must differ from the first. Each optional action has its own decline choice. Illegal
targets are independently skipped. Targeted optional tap/untap instructions after an
optional payment retain their own decline choice and choose their target before payment.
Existing action, target, payment, and continuation machinery is reused; no new saved state.
See [RULES_OPTIONAL_TAP_SEQUENCES.md](RULES_OPTIONAL_TAP_SEQUENCES.md).

Validation: **19 focused scenarios passed**, including Hidden Strings encoding and
combat-triggered recasting with two fresh targets; replay and save/load round trips;
all/one target becoming illegal; payment followed by declining the action; and finishing
Anatomist's choices before zero-toughness state-based actions (704.4). **376 selected
regression tests passed** (overlaps the focused set before the final additional scenario).
Ruff, mypy (346 source files), and diff whitespace checks passed. Logs:
`/tmp/fyodor-optional-tap-final-scenarios.log`, `/tmp/fyodor-optional-tap-regressions.log`,
and `/tmp/fyodor-optional-tap-mypy.log`. No fresh complete backend suite, commit, push,
or deployment was performed. Preserve all earlier local changes.

## Name-group costs and alternative payment nouns

Five more Commander-legal cards are now FULL: **Transmutation Font, Soul Diviner,
Ormos, Archive Keeper, Chandra's Regulator, and Sphinx of the Chimes**. Current full-pool
inventory: **27,618 FULL / 4,450 PARTIAL** out of 32,068; possible commanders:
2,942 FULL / 3,501. Compared with `/tmp/fyodor-outside-final-inventory.json`, the final
`/tmp/fyodor-cost-groups-final-inventory.json` contains exactly these five promotions
and **no previously FULL cards lost support**. The user's request to finish every
partial card is still outstanding; these counts do not represent completion.

`CostComponent.names` constrains whole selected payment groups, reusing dynamic
`card_names.names_of` for split and nameless objects (CR 201.2a–b). Availability and
actual choices are checked before committing costs (118.3, 601.2h, 602.2b). Name-group
costs remain activation-only. Alternate singular discard descriptions reuse selector
alternatives; comma-separated permanent types within a counter cost are normalized
before splitting payments. Unknown and ambiguous wording stays unsupported.
See [RULES_NAME_GROUP_COSTS.md](RULES_NAME_GROUP_COSTS.md).

Validation: **35 focused scenarios passed**, including real Oracle abilities, invalid
payments despite another payable group, private resumable choices, replay and save/load,
Ormos's empty-library replacement, all three Font token choices, and Regulator's loyalty
copy with payment accepted/declined. **374 selected cost/activation regression tests
passed** (overlaps the focused set). Ruff and mypy (346 source files) passed, as did
`git diff --check`. Logs: `/tmp/fyodor-cost-groups-scenarios-final.log`,
`/tmp/fyodor-cost-groups-final-regressions.log`, and
`/tmp/fyodor-cost-groups-final-mypy.log`. No fresh complete backend suite was run for
this batch. Earlier local changes remain uncommitted; no push or deployment performed.

## Bulk deck library for offline play (2026-10-18)

Decks → Import multiple decks now previews and imports multiple exported files or public Archidekt
URLs. Lists persist in the existing host database; optional artwork jobs are awaited and checked.
Failed imports do not stop later decks, and artwork failures keep the saved list while reporting
incomplete downloads. Unresolved cards remain visible for review. The host data survives restarts;
this is a host library, not per-browser storage or a player-owned outside-the-game collection.

Validation: frontend production build/typecheck passed; all 77 frontend unit tests passed;
2 browser tests passed (bulk save with an invalid file, reload with external requests blocked,
and existing offline gameplay). All 7 deck API/persistence tests passed, including two decks
reopened after recreating the app with network access disabled. Ruff and diff whitespace checks passed.

## Personal imported collections and Commander permissions

The user confirmed both remaining card-rule automation and personal imported-deck collections.
LAN players now use **Bring a deck → My decks** to import multiple files or public Archidekt
URLs. Successful imports save normalized offline lists on the player's browser/device, with
no silent twenty-deck truncation. **Export My decks** creates a list-only backup that can be
imported at another device or table address without Internet. Older URL-only remembered decks
must be opened once online to obtain an offline list.

All saved personal decks automatically supply the submitting player's private collection.
Distinct deck quantities are summed; refreshing the same Archidekt source replaces its old
version. Tokens/maybeboard entries are excluded, and cards already represented in the starting
game are subtracted. Importing or forgetting decks synchronizes even after a playing deck was
selected; changing the collection clears readiness. Host-library access remains local-only.

Optional companion selection uses this owned collection and validates the complete starting
deck, including quantities and commanders, plus Commander legality, identity, and singleton
rules. Collection metadata is outside all game zones, owner-only even under player control
(CR 723.4), and survives replay, save/load, and offline host restart. Old saves default it empty.

**Rules correction:** under CR 2026-09-25 **903.11**, ordinary Wishes and Learn cannot import
traditional cards into Commander, even from an explicitly owned collection. Companion has an
explicit rule exception. The earlier assumption that collection membership alone would enable
Wishes in Commander was incorrect. Unrecognized outside wording and outside-card selection
in other formats retain the manual fallback. Karn's combined outside/exile option stays partial.
See [PLAYER_COLLECTIONS_AND_OUTSIDE_GAME.md](PLAYER_COLLECTIONS_AND_OUTSIDE_GAME.md).

Twelve more cards are FULL: Burning Wish, Cunning Wish, Living Wish, Glittering Wish, Golden
Wish, Death Wish, Wish, Mastermind's Acquisition, Fae of Wishes // Granted, Legion Angel,
Spawnsire of Ulamog, and North Wind Avatar. Their gameplay scenarios preserve the other effects,
including self-exile, life loss, both Mastermind modes, Adventure, and token mana abilities.
A fresh whole-pool scan reports **27,613 FULL / 4,455 PARTIAL** of 32,068 Commander-legal
cards; possible commanders remain **2,941 FULL** of 3,501. No previously FULL card was lost.

Validation: **342 core/API/storage/privacy tests**, **73 companion/collection tests**,
**19 outside-permission cases** and **9 review regressions** passed (counts overlap between
suites). Backend Ruff and mypy passed (346 source files). All **81 frontend unit tests** and
the production build passed. The final **3 browser tests** passed, including separate host and
remote guest contexts, successful imports alongside an invalid file, reload, portable backup
export/reimport after erasing the local library, offline reuse, starting a game, and collection
privacy. `git diff --check` is clean. The full backend suite was not rerun on this final batch;
the earlier full checkpoint and its corrected stale assertions are described below.

**All-card automation remains unfinished: 4,455 cards are PARTIAL.** These changes are local,
not committed or pushed.

## Ordered resolution, keyword counters, and cost-exiled copies

The next local batch promotes **11 additional cards to FULL**: Ugin, the Spirit Dragon;
Lightning Runner; Blaster Hulk; Emissary of Soulfire; Rot-Curse Rakshasa; Gisa, Glorious
Resurrector; Kozilek, the Great Distortion; Osgir, the Reconstructor; Tawnos, Solemn
Survivor; Dollhouse of Horrors; and Knollspine Invocation. Thirty-five new real-Oracle
scenarios exercise the additions, with replay and save/load checks.

Capabilities: ordered optional energy payments and reflexive targeting; shared number words
for putting permanents from hand; complete exalted/decayed counter abilities with layer-six
timestamps; retained keyword counters outside the battlefield; persistent decayed grants;
pronouns bound to newly returned linked objects; card-mana-value activation-cost X;
copies of a chosen cost-exiled object, including last known information after it leaves
exile; and copy exceptions adding Artifact without also adding Creature.
See [RULES_ORDERED_PAYMENTS_AND_KEYWORD_COUNTERS.md](RULES_ORDERED_PAYMENTS_AND_KEYWORD_COUNTERS.md).

A fresh whole-pool scan reports **27,601 FULL / 4,467 PARTIAL** of 32,068 Commander-legal
cards, and **2,941 FULL** possible commanders of 3,501. Compared with the preceding local
batch, all 11 promotions have scenario coverage and no previously FULL card lost that status.

The full backend checkpoint (before the final decayed-grant/cost-copy additions) ran
**16,016 passed, 3 failed, 1 skipped**. Its three failures were obsolete refusal assertions
for newly supported exalted/decayed counters and Chthonian Nightmare. The assertions now
check supported behavior, while rad counters and Relentless Dead remain negative cases.
The one skip is an existing empty parameter set in `test_rules_wave6a_permanent_effects`.
The staged cost/copy/counter regression run passed **478 tests**. After integration, all
**77 tests** in the new scenario suites and updated language/reanimation suites passed.
Backend Ruff and mypy passed (345 source files), and `git diff --check` is clean.
A full-suite pass on the final source is not claimed.

**All-card automation remains unfinished.** Player-owned imported collections and their
outside-the-game choices also remain pending; the saved host deck library is separate.

## Local automation additions (2026-10-18)

The checkout adds energy replacements and paid/lost history, sequential energy payments,
relative selector unions, additional P/T wording, announced activation-cost X, and spell/ability
unions. See [RULES_ENERGY_AUTOMATION.md](RULES_ENERGY_AUTOMATION.md) and
[RULES_WORDING_AUTOMATION.md](RULES_WORDING_AUTOMATION.md).

Eighteen additional cards classify FULL with real-Oracle scenarios: Izzet Generatorium,
Aether Refinery, Territorial Aetherkite, Localized Destruction, Wrath of the Skies, Die Young,
Aether Spike, On Wings of Gold, Glistening Deluge, Take to the Streets, Fistful of Force,
HELIOS One, Chthonian Nightmare, Hourglass of the Lost, Resonance Technician,
Confiscation Coup, Jolted Awake, and Spider-Sense. The 59 new scenarios include replay and save round trips.
Old saves default the new energy-loss history to empty; prior payments are not reconstructed.

The energy checkpoint passed **15,921 tests, 56 skipped**. The final integrated affected suites passed
**612 tests with no skips**, including all 59 new scenarios and the database-backed reviews.
Backend Ruff and mypy passed (345 source files); `git diff --check` is clean. The 55 real-card reviews formerly
skipped due to a hardcoded database path passed against the installed catalog after that fix.
The named-token copy regression selects the actual creature ID and asserts the result instead of skipping.

Whole-pool comparison: FULL **27,572 → 27,590**, PARTIAL **4,496 → 4,478** of 32,068
Commander-legal cards. Possible commanders remain 2,937 FULL out of 3,501.
The final measurement reuses the whole-pool snapshot and recomputes the only card matching the final
spell-list union addition (Spider-Sense). No previously FULL card lost that status.

**All-card automation remains unfinished.** The remaining-capability queue below still applies;
unsupported abilities retain their manual fallback. Local changes are not committed or pushed.

Written 2026-10-18 at the end of the session that built PR #17: rules-engine waves 52 and 53 on top of PR #16
(waves 30–51, merged). Every wave had an Opus head review. Numbers were checked against local runs on the final
head. Sections further down ("What PR #15 added" and later) were written for PR #15 and are kept as history; where
they disagree with this top part, this part wins.

## Current repository state

| | |
|---|---|
| Repository | `NeptunesSloth/Fyodor` |
| `main` | PRs #7–#16 (waves 1–51). |
| Open PR | **#17** (`claude/nice-babbage-dfbc5f`, draft): waves 52 and 53, each with an Opus head review. |
| GitHub CI | Every job still fails in 2–3 s without a runner (`runner_id: 0`, no steps run), on `main` too. An Actions account or runner problem (minutes, spending limit or outage), not the code; PR #17 has a comment saying so. Verify locally until it is fixed. |
| Agent branches | `claude/wave52*`, `claude/wave53*`, `claude/review52*`, `claude/review53`, `claude/int53` were local only: all merged into #17. |

## Last known test status (PR #17 head)

| Check | Status |
|---|---|
| Backend ruff / mypy (`app tools`) | Clean. |
| Backend pytest (full, `-n 4`) | 15,947 passed, 0 failed on `97ba6d8` (the reviewed wave 53 head plus the Codex LKI fix). |
| Frontend tsc / vitest | Clean; 72 tests passed (wave 53 touched `RulesHud.tsx`). Playwright not rerun. |

The full suite takes about 15 minutes with `-n 4` on an idle 4-CPU machine, an hour with `-n 2` while agents run.

## Current Commander coverage

Data: Scryfall snapshot 2026-10-17, Comprehensive Rules 2026-09-25 (32,068 Commander-legal cards).

| | PR #16 (`main`) | Wave 52 | **Wave 53 (PR #17 head)** |
|---|---|---|---|
| FULL | 27,174 (84.7%) | 27,300 | **27,572 (86.0%)** |
| Possible commanders FULL (of 3,501) | 2,915 | 2,919 | **2,937** |

No card that is FULL on `main` lost FULL in PR #17 (per-card diff of `coverage.of_card_data` over every
Commander-legal card).

## What PR #17 added

- **Wave 52 (wording sweeps, +126):** four Sonnet agents on the `if_you_do`, `trigger_other`, `static_other` and
  `activated_other` + `counters` families (Chain spells, escape on instants/sorceries, draft-matters lines,
  Counterbalance, Delay, Valakut, Case enter triggers, Doubling Cube, Witch Engine …). Review 52 fixed The Great
  Goblin and Paroxysm, among others; review 52b proved the ten side-effect promotions. The Wishes were reverted:
  CR 903.5e, Commander uses no sideboard.
- **Wave 53 (four new engine systems, +272):**
  - 53A `player_relative.py`, `player_zones.py`, `player_choices.py`: selectors tied to a player named earlier
    ("target creature that player controls", dependent target groups, a named player's hand/library/graveyard as
    the object set, looks and searches of another player's zones kept private).
  - 53B `chosen.py` (design docstring at the top): chosen creature type, color, card type, basic land type,
    number and card name used as filters everywhere (selectors, costs, bans, prevention, protection, layers,
    triggers, permissions).
  - 53C `block_events.py`: "becomes blocked", per-blocker triggers, "blocked by N or more", block-pair relations,
    can't-be-blocked-by riders; attaching to a target (attach with "when you do", back-face attach, named Aura tokens).
  - 53D `group_choice.py`, `pile_groups.py`: each player chooses in APNAP order, secret ballots revealed at once,
    bids, guesses, auctions; piles (700.3) including face-down piles. `looking.py`'s face-up piles moved here;
    `piles_legacy.py` keeps the old resume steps only for games saved before wave 53D.
  - Review 53: an amount naming two different targets is refused (115.1); old-save pile resume; full-card parse
    diff base vs head (no FULL lost, 22 changed readings checked by hand); no hidden-information leak found.
- Five pins that were red on `main` (stale since wave 51G) and the Stick Together pin (wave 53D) were updated.

## Open items from PR #17 (next steps, most important first)

1. **Review the rest of wave 53.** The head review covered hidden information and the generic hot-path changes;
   it did not re-check most of the 272 newly FULL cards or these rules calls: Phyrexian Portal's pile choice and
   shuffle, Thieves' Auction's end, Toymaker's count (53D); Goblin Flotilla's watch end, attach "if you do" on a
   failed attach, "cast from your graveyard" as owner = controller = caster, Sworn Defender as layer 7b (53C);
   Yusri / Squee's Revenge coin flips, Harsh Judgment's redirect, Rukarumel's union, Petrified Hamlet before its
   trigger resolves (53B); Fall of Kroog's two damage events, Afterlife from the Loam's sequential puts (53A).
2. **Product decision pending:** Wishes / Learn and "outside the game" (CR 903.5e: no sideboard in Commander;
   casual play allows your collection). Today the Wishes are manual and Learn never fetches a Lesson.
3. Unbounded "choose a number" is offered as 0..40 (Squall, Squee's Revenge, Void, Sanctum Prelate).
4. Systems still missing, by cards they block (sole): Unfinity stickers/tickets (~42) and Attractions (~23) (need
   deck format + UI), planeswalker-loyalty wordings (~29), energy wordings (~28), phasing wordings (~20),
   poison/infect wordings (~18), casting a copy of a card (707.12, ~16), "exile until ~ leaves" (~15),
   text-changing (~12), banding (~20), named-card tutors (Lobotomy family).

## What PR #15 added

The PR description lists every wave. In short:

- **Waves 19–21:** long-tail wording sweeps.
- **22A–22F engine tracks:** layers (Blood Moon, Humility, Opalescence), prohibitions and card names,
  replacements and the 616.1 order prompt, linked objects, event history, casting costs.
  `tools/inventory.py` and `docs/AUTOMATION_INVENTORY.md` list every blocker per non-FULL card.
- **Waves 23–26:** player filters, villainous choice, Pacts, value grammar, exploit, crew and saddle, gift,
  copy exceptions, speed, soulbond, dice, loops, counter kinds, flip cards, airbend, Adventures and MDFC
  faces from exile, join forces, eminence, "<group> target player controls", opponent-library searches,
  paid X, forage, collect evidence, paired fights.
- **Wave 27:** the last wording sweep (+32).
- **Wave 28 (engine):**
  - playing a card during resolution, lands included (608.2g);
  - draw replacements and one life-loss choke point (`replace.lose_life`);
  - abilities granted to spells, and hand-activated abilities named on the stack;
  - chosen-cost mana abilities during payment prompts (`Rules.payment_outer`);
  - "where X is" values read from the trigger event.
- **Wave 29 (correctness):**
  - priority hints 50× faster (`read_pass.py`);
  - layer derivation state made thread-local; two games derived at once used to corrupt each other;
  - face-aware cascade, discover and suspend;
  - no 20-target caps;
  - Mad Wizard's Lair reveals only cards actually drawn;
  - hideaway (702.75) and "your life total can't change".

The head reviews found and fixed about 130 real bugs across the PR, each with a regression test.

## What PRs #13 and #14 added

- **Waves 7R–14A (PR #13):** reviews of waves 7–9, then reanimation, `static_other`, "if you do", transform,
  keyword meanings, trigger grammar, hand disruption and name searches, small clusters, event triggers and
  intervening ifs, counters/clash/detain/suspect/dice, keyword batches, "where X is", per-opponent targets,
  control/land types, emblems, multi-block, cast-a-copy and prepared, phasing, untap limits, attacker damage
  division (510.1c).
- **Independent review of 7R–14A (PR #14):** five areas; fixes include the last player winning past "can't
  win" (104.2a), a hand-content log leak after private looks, priority returning to the caster after a cast
  trigger (117.3c), phasing/blocking bugs, Room/prepared copies, back-face mana value.
- **Sweeps 15A–17D:** the long tail of `static_other`, `trigger_other`, "if you do", activated/counters/X,
  keywords (training, evolve, mentor, myriad, backup, spectacle, surge, blitz, warp, bestow, riot, ninjutsu,
  embalm, aftermath, fuse, awaken, dredge as an optional replacement), Class levels (716), prevention riders
  and redirection, mana for/with restrictions, waterbend, teamwork, cipher, conspire, -1/-1 counter and mill
  triggers.
- **Systems 18A–18H** (each Opus-reviewed; the reviews fixed 51 bugs, including four hidden-information leaks):
  hidden exile and face-down objects (foretell, morph/disguise/manifest/cloak, piles); mana provenance and
  spending restrictions (Cavern of Souls, Opal Palace, K'rrik); opening-hand actions and voting; mutate and
  meld (merged permanents, rule 730); casting extras (overload, entwine, splice, prototype, disturb,
  harmonize, jump-start, encore, craft, emerge, casualty, melee, provoke, reconfigure, recover, enlist,
  assist, amplify, miracle); copying abilities, borrowed abilities and granter references; Rooms and
  Sylvan Library's private draw record; controlling another player (723, Mindslaver, Opposition Agent).

## What PR #12 added

Each wave has its own test file `backend/tests/test_rules_wave<N><x>_*.py`, and its code is marked
`wave <N><X>` (`grep -rn "wave 7C" backend/app`). All scenarios use real Oracle text with replay and
save/load checks.

- **Wave 5** (catch-all families split out in `gap_rank`): mana riders and tap-for-mana triggers, stack
  interaction (change target, Mana Drain), combat rules (attack costs 508.1d, extra combats), trigger
  multipliers / trigger words / put-back, cast limits / protection grants / player shields, type-setting
  statics and entry forms, paid X and enter costs (Mox Diamond), counters. **5R review** demoted
  Panharmonicon, Ancient Greenwarden, Yarok, Virtue of Knowledge and Naban (whether "create a token"
  triggers are multiplied is unsettled: `trigger_multipliers.ENTERING = False`), and fixed token-kind
  batching, a reflexive-trigger renumbering crash, X in the cast log and derive performance.
- **Wave 6**: next-untap / bounce forms / turn grants (6A), damage history and prevention wordings (6B),
  Roles / decayed / token and pump grammar (6C), trigger conditions including 603.8 state triggers and
  "exiled with" (6D), either-costs / exert / keyword triggers (6E), each-may and removed mana (6F).
  **6R review** fixed: "[A] and [B] your opponents control enter tapped" also tapped the controller's own
  permanents (Thalia, Heretic Cathar; Frozen Aether; Kismet; Blind Obedience); each-may payments were not
  simultaneous (now `pay_deferred`, 101.4); Voyager Staff and Hide on the Ceiling were wrongly refused; two
  rules-bearing prefixes were read as flavor words.
- **Wave 7**: cast-timing restrictions (7A, `cast_timing.py`); activation conditions, any-player
  abilities, adapt (7B); counters, second pass: shield counters, counter-put triggers with `Event.group`,
  power-up, "enters with your choice of counter", suspend self-exile (7C); turn watches "whenever … this
  turn" and "when you next cast" (7D); activated abilities, second pass: creature lands, snow mana, coin
  flips, choice grants, attach abilities, switching P/T, block effects (7E); the untap-step choice and "for
  as long as ~ remains tapped" (7F).
- **Wave 8**: modular, partner with, extra turns (a LIFO queue, `extra_turns.py`), split second, one-shot
  extra land plays (8A); superlative conditions (`extremes.py`), scry/surveil events, Dark Confidant,
  per-player life loss (8B); objects a payment used (`pay_objects.py`), mill and exile-from-hand
  payments, a choice of counter (8C); enter counters conditioned on this turn's history, the Rings,
  attached-count pumps, half-life loss (8D).
- **System 18H (controlling another player, CR 723)**: `app/game/control.py` (who decides, `acting_as` routes an
  intent's seat; `can_see` shares what the controlled player sees, never a sideboard, only while controlling),
  `rules/player_control.py` (Mindslaver, Worst Fears, Emrakul "next turn" effects: pending until that player's
  turn begins, latest wins; Opposition Agent: the search decision's `decider`, found cards exiled + playable,
  any-color mana). Manual: Word of Command, Cruel Entertainment, Secret of Bloodbending (a combat phase),
  Dominion Bracelet / Cosmic Cube (other unread wordings), Sorin Markov's -3. Review: control is bound to the turn
  number it began on (a turn passed by hand ends it) and starts before that turn's untap choices; a departed
  controller/decider hands choices back (800.4a); a controlled player may only concede (`session.CONTROLLED_MAY`:
  table tools, card automation and undo wait); Opposition Agent also covers Gifts-style and own-library name searches.
- **Wave 9A**: discover, "where X is" keyword actions (bolster, amass, connive, endure), "the amount of
  mana spent to cast", "creatures that died under your control this turn".

## Known shipped limitations and open items (written for PR #15)

Still manual on purpose (each has its reason in code, mostly `coverage.REFUSED`, refusal checks in
`scripts.define` or module docstrings):

- **Reflexive triggers** reading the sacrificed object anywhere other than its power, toughness or
  mana value (Surtland Flinger's "was a Giant", Minsc & Boo), several sacrificed objects, mandatory
  forms (Tip the Scales).
- **Chosen selectors**: Roaming Throne, Cloud Key's chosen card type, protection from the chosen color;
  a trigger whose source left the battlefield matches nothing for "the chosen type".
- Lim-Dûl's Vault, Protean Hulk. (Sylvan Library: wave 18G, `drawn_toll.py`; the per-card "drawn this turn"
  record is `TurnLog.drawn`, private. Jandor's Ring's "discard the last card you drew this turn" cost can use it, not done.
  Djinn of Wishes was manual only for want of playing a land mid-resolution, no unsettled ruling: wave 28A plays a card as an
  effect resolves, `permissions.free_cast` "play", 608.2g / 305.2a-b / 305.3 / 712.12.)
- Granted casts (wave 29B, `granted_casts.py`): the "cast it?" choice of cascade, discover, ripple, suspend and rebound offers every half / face
  that is a spell ("yes" = first half / front, "yes@1" = Adventure / second half / back face; `RulesState.free_cast_faces` is the one
  `casting.cast_free` takes). Each is checked on its own against the cascade ("resulting spell's mana value is less", 702.85a) / discover
  ("N or less", 701.57a) value and the cast prohibitions (601.3); the card in exile keeps the combined / front / creature mana value that
  stops cascade (709.4b, 712.8a, 715.4). With no way left to cast it the question is skipped and the declined outcome happens. Ripple's "same
  name" is one name in common (201.2a, 709.4a). A declined cascade card lands at a random place among the cards put on the bottom before the
  question (702.85a: all of them in a random order). A suspended modal double-faced card's land face is played ("play it", 702.62a; 305.2a-b,
  305.3), the only one of these that plays rather than casts.
  Review 29B: a half / face that can't be cast for a public reason (`casting.free_cast_problem`: no legal target 601.2c, no mode 700.2a,
  205.4e, a mandatory additional cost that can't be paid) isn't offered (its answer was a dead end: the free cast's target choice couldn't be
  cancelled); a cost part read from the hand and mana aren't checked ahead (hidden; hand-activated mana). A free cast begun as an effect
  resolves is recorded (`RulesState.free_cast_then` with `granted`): cancelled at a target (now allowed, `casting._announcing`) or at its
  payment, the card goes where a card not cast goes (bottom / hand / exile / graveyard) instead of staying in exile with its grant.
  Known gap: the order of cards put on the bottom "in a random order" is readable from the log (one move line per card, as before 29B).
- **Copies**: cast-a-copy only as "[exile a card and] copy it / that card [N times]. You may cast the copy without paying its
  mana cost" (wave 13C, 707.12: `copying.copy_cards` + `permissions.FREE_COPY`; the copy is made in the card's own zone;
  a non-free "You may cast the copy", "cast the copy by paying …" and copies of imprinted / "exiled with" cards stay manual),
  Prepared (wave 13C, 722): `rules.prepared` (object -> its exiled copy, face 1), "enters prepared" / "becomes prepared" /
  "isn't prepared", the copy is cast for its normal cost (cast_grant "prepared") and unprepares the permanent; a prepared
  token or copy of a permanent is not prepared (no tracked prepare spell). Also left: "each other object it could target" (Zada), Garth One-Eye / Magar,
  linked abilities (707.7), melded and reversible sources.
- **Mana**: restricted mana added by spells (Geosurge, Karn), "that spell can't be countered" riders,
  restrictions on costs rather than spells, Mana Drain, exhaust mana abilities. Snow mana `{S}` (wave 7E) is paid only by tapping a snow
  source during payment; snow mana already in the pool never pays it.
  A mana ability whose cost a cost modifier changes (Gloom on a white enchantment) is left to the
  player. An enchanted land whose own {T} ability restricts spending is left to the player while
  enchanted.
- **Replacements: draws, life, mill** (wave 28B): a draw replaced by its own instructions ("If you would draw a card, instead look at the top
  three … / exile the top two … / you draw two cards and lose 1 life": `draw_bodies.py`, run once the draws before it have happened, 121.6b;
  `then` None sites log it for the players), "you may … instead" (optional, like Dredge), "The next time you would draw a card this turn"
  records (Words of Worship / Wilding / Waste; spent by the first draw they replace), count-level draws (121.2a: Quantum Riddler, Alms Collector),
  "while you have no cards in hand / N or less life" conditions, and a life-loss choke point (`replace.lose_life`: effects, payments of life — 119.4,
  118.11 — and the life damage causes, 120.3a: Bloodletter of Aclazotz) plus mill counts (`replace.mill_counts`: Bruvac, The Water Crystal).
  Still manual: "first time you would draw each turn" (Reed Richards, Scion of Halaster), Island Sanctuary (skip + attack restriction), draws
  that need a player choice from another player (Zur's Weirding, Breathstealer's Crypt, Chains of Mephistopheles), library-of-another-player
  bodies (Shared Fate, Uba Mask), "put into a pile" bodies (Parallel Thoughts, Mangara's Tome), Abundance, Archmage Ascension, Words of War /
  Wind (targets, "each player returns"), Aladdin's Lamp / Ring of Ma'rûf (X, outside the game), Plagiarize (a targeted record).
  Review 28B: a mana ability's "Draw a card." and "deals 1 damage to you" go through the draw and life-loss replacements (a mana ability
  can't pause: a body there is left to the players); Alms Collector's "each draw a card" are one-card instructions Quantum Riddler may still
  change; one call's life gains are simultaneous for Phial (702.15e). Paying life under Bloodletter: no ruling names it — 119.4 (paying life is
  losing it; affordability is the cost's amount), 118.11 (a cost's actions may be modified) and the Invigorate ruling (2020-08-07: a cost
  whose action a replacement changes can still be paid) decide it: the payment is doubled. The two known gaps (a mana ability's damage not seen
  by damage replacement / prevention; Mad Wizard's Lair revealing cards a "draw two instead" drew) are closed in wave 29C (below).
- **Silent caps, leaks and restrictions** (wave 29C, the open items of the wave 27 / 28 reviews): casts and activations take up to
  `actions.MAX_TARGETS` = 250 targets (601.2c; it was 20, so "up to X target …, where X is …" and "any number of target …" were clamped): one
  limit shared by the intents, target counts, division (601.2d), Choose amounts and the parser; "up to X" over it says so in the prompt, an
  exact "X target …" over it is refused; arrows come in chunks of 20 (`Plan.target_arrows`). A player may pay all their life (119.4: the Phyrexian
  auto-payer stopped at life = payment); life other costs of the same spell pay is reserved first (`Plan.reserved_life`), and several "Pay 1
  life" mana sources can't take more than the life total. "Draw N cards and reveal them" reveals only cards drawn without a replacement
  (121.6c, 614.11b and the Sindbad / Fa'adiyah Seer / Pact Weapon / Jace, Mirror Mage rulings: "even if the draw is replaced by another
  draw": Phial of Galadriel, Blood Scrivener, Thought Reflection — `TurnLog.drawn_replaced`). Review 29C: when a replacement changed the
  NUMBER the instruction draws (121.2a / 616.1g: Quantum Riddler, Alms Collector — `TurnLog.drawn_counted`) it is UNSETTLED whether "them"
  covers those cards (614.11b read literally: none; 121.2a's "the instruction is modified": all; no ruling) — Mad Wizard's Lair hands the
  reveal and the free cast to the players (a manual_resolution decision), revealing and offering nothing. "If you do" after a draw (review
  29C, 118.12 / 118.11: the player chose to draw "regardless of what events actually occurred"; the Psychic Vortex and Notion Thief rulings)
  holds once the draw was started, whether a replacement took it (Underrealm Lich, Notion Thief) or the library was empty; a declined
  "may draw" binds nothing. Intents carry MAX_TARGETS per target group (× `MAX_GROUPS` = 10 in all: "target creature … each of X target
  creatures" has X + 1); the engine's target arrows stop at 190 on the table (it refuses the 201st). A mana ability's "deals 1 damage to you" is a damage
  event of `replace.damage_outcome` (`casting.mana_ability_damage`): replacement / prevention / shields apply; two effects whose order matters
  are logged for the players (a mana ability can't pause, 605.3a). Caps removed: convoke / improvise / delve lists in the tap-mana prompt
  (the table clicks only listed helpers), "pay any amount of {E}" (60 → 250, said in the prompt), untap-lock lists (250 → all) and
  may-stay-tapped candidates (50 → all). Still bounded, loudly: multikicker count ≤ 20, X ≤ 1000, one choice answers with ≤ 250 options.
- **Replacements** (wave 22C): counter putters ("If you / an opponent would put …": Vorinclex, Lae'zel, Pir; the
  putter is `by`, 122.6a; review 22C: counters "given" are put — 122.6, 701.34a — so infect/toxic poison is put by the
  source's controller, 120.3b/g, and "target player gets N" by the effect's controller), "reveal ~ and shuffle it into its owner's library instead" (Blightsteel, Nexus of Fate),
  "exile instead" with a rider (Kalitas token, Head of the Hunt reflexive trigger, life), "If it would leave the
  battlefield, exile it instead" (Whip of Erebos family), and the 616.1 choice between differing graveyard
  replacements (the card stays put and its controller is asked before priority: `pending_616`). Still manual:
  Academy Manufactor and Divine Visitation (token replaced by another:
  ordering with the "plus a Food" statics is unsettled), exile with
  counters / linked exile (Dauthi, Valgavoth, Darkness Crystal), Loading Zone ("creature, Spacecraft, or Planet").
- **Costs**: K'rrik and Dream Halls (per-mana payment), Suppression Field (crew and unearth skip the
  cost-modifier path), activation costs that depend on a target, "Remove X counters from among …",
  comma-listed sacrifice choices.
- **Modal**: "choose X/up to X", "choose two at random", modes with "you may", target groups or
  divisions, restriction lines after modes.
- **"Unless pays"**: "each opponent … unless they pay" (simultaneous edicts), "unless any player
  pays", choice of costs, "counter that spell or ability" triggered by targeting.
- **Keywords**: devour, graft, sunburst, amplify, dredge and level up (in progress on
  `claude/wip-wave9d`), airbend, waterbend, non-mana morph costs, warp, max speed, the dungeon Arena room,
  attack costs not weighed by goad, annihilator and myriad as granted keywords, ward Auras
  (702.16n), land-type-setting Auras (305.7).
- **X**: Torment of Hailfire (repeated per-opponent choices), "investigate X times", "up to X target"
  in triggers, delayed triggers (107.3n) don't receive X.
- **Battles**: a defeated Siege is cast transformed by hand.
- **Transform** (wave 11A, 701.27 / 712): "transform ~ / this creature" (the source only), "exile ~, then return it to the battlefield
  transformed", "return it … [tapped and] transformed" and Saga III turn the face over (`keyword_actions.transform`,
  `RulesState.transformed` for 701.27f, `Move.back_ids` for 712.14a). Not read: "transform it / target …", delayed "transform",
  "transforms into" triggers (701.27e), disturb, craft, modal and meld cards, casting a card transformed, copies of a back face (MV 0).
- **Merged and melded permanents** (wave 18D, 702.140 / 730 mutate, 701.42 / 712.4 / 712.21 meld; `app/game/merging.py`, `app/rules/merged.py`):
  one permanent is one `CardInstance` (the shell: its id is the object's identity) whose card fields are the topmost component's and
  whose `merged` lists every card / token (`MergedPart`, topmost first; `melded` for a meld pair, the shell then wearing the combined
  back face). `characteristics.merged_of` adds every component's abilities (a lower card's own name is read as the permanent's) and sums
  a melded permanent's front-face mana values; `ops.move_card` breaks the pile up when the permanent leaves the battlefield (a token
  component ceases to exist; the commander is the card the shell becomes for a move to hand / library / command zone so 903.9b-c work
  as for any commander, `Move.rest_zone`). "Mutate {cost}" is an alternative cost (tag "mutate", offered only with a non-Human creature
  you own that is `merged.mergeable`), the spell targets it, resolves into `Merge` after an over / under decision (illegal target:
  creature spell, 702.140b), emits the "mutated" event ("Whenever this creature mutates"), and "the number of times this creature has
  mutated" is the pile size minus one. Meld: "exile them, then meld them into X" (condition "you both own and control ~ and a creature
  named Y", names carried as `meldname:<hex>` through the grammar) is the `meld` primitive: both cards exiled, then one `Meld` step
  and the normal entry path. Refused (manual): mutating onto a face-down, double-faced, flip, copy, melded or copied-over permanent or
  with a token / copy spell, a second commander in one pile, copies of a merged or melded permanent or of a mutating spell,
  "cast from your graveyard using its mutate ability" (Brokkos), Mishra, Claimed by Gix (enters tapped and attacking), The Meld Hound,
  Pollywog Symbiote, Surgeon General Commander ("augment"). A pile leaving is one permanent leaving (one leave / dies
  trigger); each other card gets its own zone-change event "from the battlefield" with no old object (`rules_state._diff`), so
  "put into a graveyard from anywhere" sees every card, and `merged.pieces` / `triggers.pile_refs` make "return it", blink, "exile
  until" and exiled-with find all of them (730.3c). Put on top / bottom of its owner's library by `to_library`, the owner orders the
  cards (730.3a); in a graveyard (and among several cards ordered together) the order is the pile's.
- **Ability-word flavor prefixes**: the deny list of rules-bearing "Name —" prefixes in
  `oracle.word_prefix` is maintained by hand; add new mechanics to it.

Known approximations (correct in normal play; listed so nobody is surprised):

- **Shield counters** (7C, 122.1c): other prevention applies first and the shield takes what is left; one
  counter is removed per simultaneous damage batch.
- **"Blocks this creature if able"** (7E): the requirement check is lenient when the blocker has a
  competing requirement (509.1c's maximum-requirements rule is not solved there).
- **Untap step choice** (7F): "you may choose not to untap" is a real decision during the untap step, with
  no priority (502.4). A skipped untap step no longer removes stun counters.
- **Split second** (8A): while a split-second spell is on the stack, the existing auto-pass may pass for a
  player who could still take a special action (turning a face-down creature up, 116.2). Not yet reviewed.
- **Partner with** (8A): the enters trigger follows CR 702.124j (search and reveal) rather than the shorter
  current Oracle reminder text.
- **Coin flips** (7E): heads counts as a win (the call doesn't change the odds, 705.2); the result is
  recorded on the table step, so replay and saves reproduce it.
- **"Each player may pay"** (6F, fixed in 6R): choices are made in turn order, then all payments happen at
  once (101.4). The older `designations.each_unless` still pays as each player chooses; this only matters
  for non-mana costs.
- **State triggers** (6D, 603.8) are re-checked when the table produces events, not when an effect ends
  during cleanup.
- **"Can't win the game"** (`win_game`) reads only printed text on the battlefield.

- **Cards cast by hand** (moved to the stack manually): X, converge, kicks and every "mana was spent"
  condition read as 0 or false. Since wave 4R the log says so and asks the table to adjust by hand.
  A spell moved onto and off the stack by hand between two engine actions isn't seen by "first spell
  each turn" or the spells-cast count.
- **Elvish Refueler**: while it's on the battlefield the engine never blocks a second exhaust
  activation; the player is trusted.
- **Conditions on an attached object** (wave 4B) read its characteristics without other statics'
  layer 4–6 grants.
- **"Loses all abilities"** (wave 4L) now also removes static abilities (Lignify ruling).
- **Group layers** (wave 22A, `group_layers.py`): group statics of layers 4-6 (Blood Moon, Humility, Opalescence,
  March of the Machines, Lattice-style colors, legendary) are solved against the table: 613.6 members per effect,
  613.8 dependencies (subject changes, 305.7 ability loss), loops in timestamp order. Not modelled: dependencies
  between per-object effects (resolved spells, Auras) and these statics beyond timestamps, 613.8a(c) for CDAs;
  conditions on a group static are read as it is solved (counts of types it leaves alone only). Manual: Titania's
  Song (leaves-the-battlefield duration), Yixlid Jailer (graveyard), Planar Nexus, Ghostly Flame, named/renamed Auras.
  Review 22A: layer-6 "lose all abilities" statics also wait for one that takes their source's ability (613.8, Dress Down +
  Sludge Monster); a lost "*" CDA leaves 0 (208.5); entry replacements, enter-as-copy and group statics are read from the
  permanent as it would exist on the battlefield (614.12: Blood Moon + shock lands / Vesuva, Humility + Walking Ballista).
  Still not modelled: 614.12 for the entering permanent's own statics (Opalescence entering doesn't see itself — correct —
  but e.g. its own layer-4 statics on itself as it enters).
- **"Whenever you discard"** triggers don't see madness discards (the turn history counts them).
- **Face-down masking** replaces a face-down card's name in log lines, prompts and option labels. It is
  tied to the cards each text refers to; `rules_view.stats` skips face-down creatures, so even their
  controller doesn't see a pumped face-down creature's real P/T (cosmetic).
- **Kept mana** (106.4) is spent last automatically instead of asking the player.
- **Firebending** keeps as much {R} as it added, as if the player spent other red first.
- **Ring-bearer** after control changes hands and back within one resolution stays the bearer.
- **Stun counters** don't stop paying {Q} untap costs.
- **Palace Jailer** whose controller left the game: the exiled card stays exiled (rule not settled).
- **"Entered this turn"** freezes only types and subtypes as the permanent entered.
- **Total/different-name target limits** are checked when targets are chosen, not again on resolution.
- From before: 800.4j simplified (the leaver's turn ends at once), 800.4a reanimated permanents
  returned instead of exiled, 610.3d for ordinary departures returns one source at a time, 701.21a
  in the echo/"sacrifice unless you pay" path, 903.9b without a remembered answer, "before attackers
  are declared" modelled conservatively, the do-once "may" memory key shared by same-named triggers,
  Karador/Kess fixtures using simplified wording.

## Rules and architecture decisions to preserve

- **Commander-only** card automation scope; coverage is measured over Commander-legal cards.
- The stored **current Comprehensive Rules are authoritative.** Never rely on remembered rules
  (use the `mtg-rules-research` skill).
- **No LLM as a runtime rules judge.** Card text is never executed; scripts are declarative data.
- **Unsupported behavior falls back to manual.** Wrong automation is worse than manual: refuse
  rather than guess. A card is **FULL** only with complete, tested behavior.
- The **rules engine is authoritative**; the renderer is not. Manual moves stay available.
- **Hidden information must never leak.** This includes leaks by omission: a question skipped only
  when the hidden answer is "nothing" tells the table that (wave 4R, Snarl lands).
- Work reusable gaps ranked by data. **Do not chase cards one by one.**
- An independent rules review comes before merging risky subsystems.
- 3D polish, plane themes, decorative toys, the command palette and final screenshots are
  **late-stage work**.
- Security: validate WebSocket messages and file imports, no path traversal, no telemetry, no need
  for Internet access during games.

## Next session start instructions

1. Start from PR #17 (`claude/nice-babbage-dfbc5f`) or `main` once it is merged. GitHub CI has had no runners
   since 2026-10-10; check before trusting a red check, and verify locally (backend ruff, mypy, full pytest;
   frontend `npm run typecheck`, `npm test`).
2. Set up: `cd backend && python3 -m venv .venv && .venv/bin/pip install -e '.[dev]' 'mypy==2.3.1'
   pytest-xdist`; the card DB with `scripts/update-cards.sh --images none` (if Scryfall's bulk endpoint is down
   for maintenance, retry later: single-card lookups keep working, bulk-data returns 503); `cd frontend && npm ci`.
3. Read this file and `.claude/skills/fyodor-game-development/SKILL.md`.
4. Finding work: `python -m tools.inventory --db ../data/cards.sqlite --out <scratch>/inventory.json -j 4` lists
   every blocker per card, with `coverage.refusal` reasons; aggregating the refusal reasons and the unparsed lines
   by phrase is what picked wave 53's systems. `python -m tools.gap_rank --family <f> --limit 1000 --ngrams <f>`
   gives per-family card lists.
5. How waves 52–53 ran: the lead wrote a shared brief, gave each agent one area, a worktree
   (`git worktree add -b claude/waveNNx /home/user/wt/wNNx HEAD`), a card list, and two helpers (a per-card
   coverage check over `tools.commander_coverage.rows`, and a real-Oracle fixture dump from `data/cards.sqlite`
   into `tests/fixtures/waveNNx_cards.json`). Agents ran only their own and touched tests; the lead merged each
   branch as it landed (resolving registration conflicts by keeping both sides), ran the full suite and a
   per-card coverage diff, then an Opus head review in its own worktree. Agents used the `caveman` (ultra) and
   `ponytail` (ultra) skills to keep token use down. On a usage limit, resume each agent with SendMessage.
6. Top families now (`gap_rank`, sole-blocker cards): static_other 693, if_you_do 477, trigger_other 457,
   counters 211, activated_other 197, this_turn_state 173, damage_sized 159, attached_events 151, x_value 131,
   instead 125, as_long_as_static 104, free_cast 89, reanimation 82, ability_word 68, unless_pays 66.
   Older follow-ups from PR #15 (below, "Known shipped limitations") still apply.

## Usage control

- This session ran five agents at a time for hours; nearly all usage came from subagents working at more
  than 150k context. Give agents smaller scopes (one family, two to four wordings) so they finish before
  their context grows, and run fewer in parallel when limits matter.
- Targeted tests while implementing; full verification at integration checkpoints. The full backend suite
  takes 2–6 minutes with `-n 8`, depending on load.

## Rooms (wave 18G)
CR 709.5: a Room is a split card with one shared type line. `RulesState.unlocked` (object -> unlocked doors, 1 left / 2 right) is the
designation; `characteristics._room` is the card with both doors (the right door's abilities carry `section=2`), `copying.with_level`
narrows it to the doors that count (a locked half has no name, mana cost or text; on the stack only the cast half), and
`scripts.definitions` drops a locked door's abilities. Casting a half unlocks it as the Room enters (`rooms.entered`; the cast face is
kept on the stack object); the unlock cost is the `unlock_door` special action (`rooms.unlock_action`); "When you unlock this door" is a
`designation` event (`counter="unlocked"`) read by `designations.facts`. Not done: "fully unlocks" / "lock" wordings (no Commander
card), and the Room cards with other blockers: Smoky Lounge // Misty Salon (restricted trigger mana), Central Elevator // Promising
Stairs, Dollmaker's Shop // Porcelain Gallery, Secret Arcade // Dusty Parlor, Charred Foyer, Cramped Vents, Greenhouse, Walk-In
Closet, Polluted Cistern, Experimental Lab. Attractions (CR 717) are not built: the lit-up numbers are per printing and not in the
card data, and the supplementary Attraction deck needs deck-building support.

## Counter kinds, suspend granted, flip cards, hone counters (wave 24C)
- `counter_kinds.py` (122.1, 608.2d): "for each kind of counter on target permanent [or player], give … another counter of that kind", "put another
  … or remove one", "choose a counter on …, give …", "remove any number of counters" (the controller says how many of each kind, kind by kind;
  `counter_moves` asks the same for "move any number of counters"). Gives are puts through the counter choke point. `target permanent or player`
  is a target selector now. Not read: "each other creature" after "choose a kind of counter on a creature" (Contractual Safeguard: other than what),
  "any number of counters" from a group of sources, "suspended card" targets (Clockspinning, Jhoira's Timebug).
- `suspend_grants.py` (702.62b): "exile it with N time counters on it. If it doesn't have suspend, it gains suspend" is the exile, the counters and
  joining `RulesState.suspended` (a card that left exile or lost its last time counter is dropped at the next upkeep, `triggers._suspend`).
  Not read: counters equal to a mana value chosen from a hand (The Eleventh Doctor), a cost exiling a card from a hand (Jhoira of the Ghitu),
  Soothsayer / Venture Forth ("the rest on the bottom in a random order").
- Flip cards (CR 710): `keyword_actions.flip` turns a layout-flip card's permanent upside down (`CardInstance.flipped`, the Kamigawa rotation the manual Flip button toggles; one-way, forgotten off the battlefield: `ops` resets it);
  `characteristics._of` reads the alternative face while it is flipped, and `_from_card_data` keeps the front's mana cost, mana value and colors (710.1c). Copying a flip card stays by hand
  (`copying.supported_source`). Flip cards with other blockers: Nezumi Graverobber, Nezumi Shortfang, Kitsune Mystic, Homura, Sasaya, Erayo.
- "enters with" under a negated cast condition ("if you didn't cast it from your hand", "unless you've cast another red spell this turn") reads
  the same condition grammar; a negated mana test stays refused (a spell cast by hand has no known payment).
- Hone counters (122.1j): +1/+0 to the creature the Equipment is attached to (`layers._hone`, layer 7c).
- "[mandatory counters]. When you do, …" is a reflexive trigger (603.12) that waits for the counters really being put (Solemnity stops it).
- Forecast (702.57a): "Forecast — {cost}, Reveal this card from your hand: …" is an activated ability from the hand (`costs.REVEAL_SELF`, `from_hand`),
  your upkeep only and once each turn (`restrictions.parse`); the reveal is shown in the log and ends at once (`cost_payment.pay`). The hand menu offers it
  (`rulesMenu.ts`). Not read: a forecast cost tapping creatures (Sky Hussar), Paladin of Prahv's "whenever target creature deals damage this turn".
- Not built (left for later): the Adversary cycle ("pay … any number of
  times"), cast-trigger riders ("that creature enters with an additional +1/+1 counter": Torgal, Kumano, Fenrir), enters-as-copy with counters (Spark Double).

## Spell grants and hand abilities (wave 28C)
- `spell_grants.py` (113.6, 604.1, 613.1f): a static "Instant and sorcery spells you control have lifelink / deathtouch / split second" (Radiant
  Scrollwielder, Soulfire Grand Master, Heartflame Duelist, Firesong and Sunspeaker (red), Pestilent Spirit, Samut) gives the keyword to the spells
  on the stack its controller controls, read afresh each time the spell is derived (`layers._derive`, like `zone_grants`): it ends when the source
  leaves. "Noble creatures you control and Lesson spells you control have lifelink" (Lo and Li) is the ordinary creature grant plus `spell_grants`.
  Lifelink and deathtouch apply to the damage the spell deals (`effects._ability_source` reads the spell's keywords on the stack, 702.15b / 702.2b);
  `split_second.on_stack` reads the spell with its grants (702.61a). "Spells you cast have …" for other keywords stays in `cast_limits`.
- "The next [noncreature] spell you cast this turn has improvise / convoke / affinity for artifacts / cascade / storm" (Archway of Innovation, Wand of
  the Worldsoul, Flockchaser Phantom, Saheeli the Gifted, Don & Raph, Dark Apostle, Sloppity Bilepiper, Smoldering Stagecoach, Crackling Spellslinger,
  Storm, Force of Nature) is `RulesState.next_spell_grants` (`NextSpellGrant`): read while the next matching spell is cast (`cast_limits.granted_helpers`
  / `granted_affinities` / `granted_instances`), used up by `history.note_cast`, ended in cleanup. A grant naming a kind of spell waits for one.
  Not read: Shadow the Hedgehog's split second "if mana from an artifact was spent" (a payment condition), TARDIS's "and you may planeswalk".
- Hidden-zone abilities (602.2a, 701.20a): `casting._create_ability` reveals a card activated from the hand for the moment the ability is created,
  so cycling, channel, transmute, ninjutsu and every other ability from the hand name their source on the stack; the rest of the hand stays hidden.
  Review 28C: ninjutsu's card stays revealed from the announcement (`keep`, 702.49b) instead of being revealed, hidden and revealed again.
  Wave 29B: a face-down creature spell given cascade or ripple by an effect (Sloppity Bilepiper, Maelstrom Nexus, Thrumming Stone) has it (708.2
  limits only its own abilities; 613.1f, 601.2a): its mana value is 0 and it has no name (708.2a), so cascade exiles the whole library and finds
  nothing and ripple matches no name (201.2a). A storm grant to a face-down spell is refused (no printed card gives a creature spell storm).
