"""Phase 4 helpers: build a Commander table from the real card DB (copy in data/), put named cards in zones, turn rules on, drive it.

Board is built by hand before the rules start (table "move" actions, as tests/test_test_opponent.board does), then automation "full" is
turned on (tests.game_helpers.turn_on: configure + the engine's AUTO payer + reconciliation "already there"), then it passes to p1's
first main phase. Every action is an ordinary recorded GameSession.perform, so history replays it.
"""
import json, os, re, sys, time, traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("FYODOR_CARD_DATA", HERE / "data"))  # a folder holding cards.sqlite

from app.cards.images import ImageStore
from app.cards.repository import CardRepository
from app.game.control import decider_of
from app.game.errors import ActionError, AutomationError
from app.game.factory import DeckCard, PlayerSetup, new_game
from app.game.history import History
from app.game.rules_state import Decision
from app.game.session import GameSession
from app.game.state import GameSettings, GameState
from app.rules import characteristics as chars
from app.storage.saves import load_payload
from tests.game_helpers import turn_on
from tools import soak

repo = CardRepository(DATA / "cards.sqlite", ImageStore(DATA / "images"))
cards = soak.CachedCards(repo)
COMMANDERS = ["Atraxa, Praetors' Voice", "Kenrith, the Returned King", "Najeela, the Blade-Blossom", "Golos, Tireless Pilgrim"]
FILLER = {"p1": "Island", "p2": "Forest", "p3": "Mountain", "p4": "Plains"}


class Missing(Exception):
    pass


def dc(section, qty, name):
    r = cards.resolve(name)
    if not r:
        raise Missing(name)
    return DeckCard(section, qty, r["name"], r["id"])


class T:
    def __init__(self, spec, players=2, life=40, filler=30, commanders=None, settings=None):
        self.spec = spec
        setups, self.want = [], {}
        for i in range(players):
            pid = f"p{i + 1}"
            sp = spec.get(pid, {})
            cmd = sp.get("commander") or (commanders or COMMANDERS)[i]
            ents = [dc("commander", 1, cmd)]
            want = []
            for zone in ("battlefield", "hand", "graveyard", "exile", "library"):
                for item in sp.get(zone, []):
                    q, n = (item if isinstance(item, tuple) else (1, item))
                    ents.append(dc("main", q, n))
                    want.append((zone, q, n))
            ents.append(dc("main", sp.get("filler_n", filler), sp.get("filler", FILLER[pid])))
            setups.append(PlayerSetup(sp.get("name", ["Alice", "Bob", "Carol", "Dave"][i]), cards=ents))
            self.want[pid] = want
        st = new_game(setups, name="Combo", shuffle=False, first_player=0,
                      settings=settings or GameSettings(starting_life=life, allow_test_objects=True))
        self.s = GameSession(st, cards=cards)
        # put the named cards where they belong (library: they stay, in order, on top)
        for pid, want in self.want.items():
            for zone, q, n in want:
                if zone == "library":
                    continue
                ids = [c.id for c in self.s.state.cards.values() if c.owner == pid and c.name == cards.resolve(n)["name"]
                       and c.zone == f"{pid}:library"][:q]
                for k in range(0, len(ids), 250):
                    self.act("p1", type="move", card_ids=ids[k:k + 250], to={"zone": zone, "player": pid})
        turn_on(self.s)
        self.to_main()

    # -- basics
    @property
    def st(self):
        return self.s.state

    def act(self, pid, **payload):
        return self.s.perform(pid, payload)

    def ids(self, name, pid=None, zone=None):
        full = cards.resolve(name)["name"] if cards.resolve(name) else name
        return [c.id for c in self.st.cards.values() if (c.name == full or c.name == name) and (pid is None or c.owner == pid or c.controller == pid)
                and (zone is None or c.zone.endswith(":" + zone) or c.zone == zone)]

    def id(self, name, pid=None, zone=None):
        x = self.ids(name, pid, zone)
        if not x:
            raise AssertionError(f"{name} not found ({pid}, {zone})")
        return x[0]

    def zone(self, pid, z):
        return self.st.zones.get(f"{pid}:{z}", []) if z != "stack" else self.st.zones.get("stack", [])

    def names(self, pid, z):
        return [self.st.cards[c].name for c in self.zone(pid, z)]

    def abilities(self, cid):
        card = self.st.cards[cid]
        from app.rules.layers import derive
        ch = derive(self.st, card, chars.of(card, cards), cards)
        return [(a.index, a.kind, a.text) for a in ch.abilities]

    def ab(self, cid, pattern):
        for i, k, t in self.abilities(cid):
            if k in ("activated", "loyalty", "keywords", "mana") and re.search(pattern, t, re.I):
                return i
        raise AssertionError(f"no ability /{pattern}/ on {self.st.cards[cid].name}: {self.abilities(cid)}")

    def view(self, pid="p1"):
        return self.s.view(pid)

    def hints(self, pid="p1"):
        return self.view(pid)["rules"]["hints"]

    def mana(self, pid="p1", **m):
        m = dict(m)
        while any(v > 0 for v in m.values()):  # (add_mana takes at most 100 of each per action)
            part = {k: min(v, 100) for k, v in m.items() if v > 0}
            self.act(pid, type="add_mana", player=pid, mana=part)
            m = {k: v - part.get(k, 0) for k, v in m.items()}

    def life(self, pid):
        return self.st.players[pid].life

    def to_main(self, pid="p1"):
        for _ in range(60):
            t = self.st.turn
            r = self.st.rules
            if t.active_player == pid and t.phase in ("main1",) and r.priority == pid and not self.zone(pid, "stack") and r.decision is None:
                return
            if r.decision is not None:
                self.answer_default()
                continue
            self.act(r.priority, type="pass_priority")
        raise AssertionError("never reached main1")

    # -- decisions
    def decision(self):
        r = self.st.rules
        return r.decision if r else None

    def answer_default(self, d=None):
        """dummy-style: first options it must choose (smallest answer), then each alone."""
        from app.game import dummy
        d = d or self.decision()
        who = decider_of(self.st, d)
        last = None
        for payload in dummy.answers(d, state=self.st, info=cards):
            try:
                self.s.perform(who, payload)
                return payload
            except ActionError as exc:
                last = exc
        raise AssertionError(f"no default answer accepted for {d.kind} {d.prompt[:200]!r} ({len(d.options)} opts, "
                             f"min {d.min_choices} max {d.max_choices}): {last}")

    def choose(self, ids, pid=None, **more):
        d = self.decision()
        return self.s.perform(pid or decider_of(self.st, d), {"type": "choose", "decision_id": d.id, "option_ids": ids, **more})

    def opt(self, pattern, d=None):
        d = d or self.decision()
        for o in d.options:
            if re.search(pattern, o.label or "", re.I) or o.id == pattern:
                return o.id
        raise AssertionError(f"no option /{pattern}/ in {[o.label for o in d.options][:20]}")

    def resolve(self, chooser=None, limit=20000, stop=None):
        """Pass priority around and answer decisions until the stack is empty and nothing is asked. chooser(t, d) -> payload or None."""
        n = 0
        while n < limit:
            n += 1
            if stop and stop(self):
                return n
            r = self.st.rules
            if r.winner is not None or r.draw_reason is not None:
                return n
            d = r.decision
            if d is not None:
                p = chooser(self, d) if chooser else None
                if p is None:
                    self.answer_default(d)
                else:
                    self.s.perform(decider_of(self.st, d), p)
                continue
            if not self.zone(None, "stack"):
                return n
            self.act(r.priority, type="pass_priority")
        raise AssertionError(f"resolve: still going after {limit} steps")

    def cast(self, name_or_id, pid="p1", **kw):
        cid = name_or_id if name_or_id in self.st.cards else self.id(name_or_id, pid)
        self.act(pid, type="cast_spell", card_id=cid, **kw)
        return cid

    def activate(self, name_or_id, pattern, pid="p1", **kw):
        cid = name_or_id if name_or_id in self.st.cards else self.id(name_or_id, pid, "battlefield")
        idx = pattern if isinstance(pattern, int) else self.ab(cid, pattern)
        self.act(pid, type="activate_ability", card_id=cid, ability=idx, **kw)
        return cid

    # -- checks
    def roundtrip(self):
        """history replays, a save loads back with its history (soak.replay_and_reload)."""
        t = time.perf_counter()
        self.s = soak.replay_and_reload(self.s)
        return time.perf_counter() - t

    def reload_state(self):
        """a fresh session from the state JSON alone (a save without history)."""
        return GameSession(GameState.model_validate_json(self.st.model_dump_json()), cards=cards)

    def log_tail(self, n=8):
        return [" ".join(p.t or "" for p in e.parts)[:240] for e in self.st.log[-n:]]

    def privacy(self):
        pv = soak.Privacy(cards)
        out = []
        for pid in self.st.seat_order:
            try:
                pv.check(self.s, pid)
            except AssertionError as exc:
                out.append(str(exc)[:300])
        return out


class Rec:
    """One JSON line per combo in results/combos.jsonl."""

    def __init__(self, name, cards_used, out=HERE / "results" / "combos.jsonl"):
        self.d = {"combo": name, "cards": cards_used, "ok": None, "notes": [], "errors": [], "timings": {}}
        self.out = out

    def note(self, *x):
        s = " ".join(str(v) for v in x)
        self.d["notes"].append(s)
        print("  ", s, flush=True)

    def err(self, what):
        self.d["errors"].append(what[-2500:])
        print("  ERROR", what[-1500:], flush=True)

    def save(self):
        self.out.parent.mkdir(exist_ok=True)
        with self.out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(self.d, ensure_ascii=False) + "\n")


def run_combo(name, cards_used, fn):
    rec = Rec(name, cards_used)
    print(f"== {name}", flush=True)
    t0 = time.perf_counter()
    try:
        for c in cards_used:
            if not cards.resolve(c):
                raise Missing(c)
        fn(rec)
    except Missing as m:
        rec.d["ok"] = "skipped"
        rec.note(f"card not in database: {m}")
    except Exception:  # noqa: BLE001
        rec.d["ok"] = False if rec.d["ok"] is None else rec.d["ok"]
        rec.err(traceback.format_exc())
    if CATCH.records:
        rec.d["logged_errors"] = CATCH.records[:5]
        del CATCH.records[:]
    rec.d["seconds"] = round(time.perf_counter() - t0, 2)
    rec.save()
    return rec


# -- engine errors that are only logged
import logging


class _Catch(logging.Handler):
    def __init__(self):
        super().__init__(logging.ERROR)
        self.records = []

    def emit(self, rec):
        txt = rec.getMessage()
        if rec.exc_info:
            txt += "\n" + "".join(traceback.format_exception(*rec.exc_info))[-2000:]
        self.records.append(f"{rec.name}: {txt}")


CATCH = _Catch()
logging.getLogger().addHandler(CATCH)


def rules(*pairs, fallback=None):
    """A chooser: pairs of (prompt regex, option picker). picker: a label regex (first match), a list of label regexes (all matches,
    in order), 'all' (every option), a player id, or a callable(t, d) -> payload/None."""
    def ch(t, d):
        for pr, pick in pairs:
            if not re.search(pr, d.prompt or "", re.I | re.S):
                continue
            if callable(pick):
                p = pick(t, d)
                if p is not None:
                    return p
                continue
            if pick == "all":
                ids = [o.id for o in d.options][: d.max_choices or len(d.options)]
                return {"type": "choose", "decision_id": d.id, "option_ids": ids}
            if pick in ("p1", "p2", "p3", "p4"):
                ids = [o.id for o in d.options if o.id == pick]
                if ids:
                    return {"type": "choose", "decision_id": d.id, "option_ids": ids}
                continue
            pats = pick if isinstance(pick, list) else [pick]
            ids = []
            for pat in pats:
                for o in d.options:
                    lab = (o.label or "") + " " + (t.st.cards[o.card_id].name if o.card_id and o.card_id in t.st.cards else "")
                    if re.search(pat, lab, re.I) and o.id not in ids:
                        ids.append(o.id)
                        if not isinstance(pick, list):
                            break
                if ids and not isinstance(pick, list):
                    break
            if ids:
                return {"type": "choose", "decision_id": d.id, "option_ids": ids[: max(d.max_choices, 1)]}
        return fallback(t, d) if fallback else None
    return ch


def timed(fn, n, every=None, rec=None, label="loop"):
    """run fn() n times; returns (times list). Records first/last-10 averages in rec.d['timings']."""
    per = []
    for i in range(n):
        a = time.perf_counter()
        if fn(i) is False:
            break
        per.append(time.perf_counter() - a)
        if every and (i + 1) % every == 0:
            print(f"     {label} {i + 1}: {per[-1]:.3f}s", flush=True)
    if rec is not None and per:
        k = min(10, len(per))
        rec.d["timings"][f"{label}_n"] = len(per)
        rec.d["timings"][f"{label}_total_s"] = round(sum(per), 2)
        rec.d["timings"][f"{label}_first_avg_s"] = round(sum(per[:k]) / k, 4)
        rec.d["timings"][f"{label}_last_avg_s"] = round(sum(per[-k:]) / k, 4)
    return per


def check_answerers(t, rec, label, max_pages=60):
    """The question open now must be answerable by each of: the turn clock's default (clock_defaults.answers), the target dummy's
    smallest answer (dummy.answers), the app bot (bot.decide on its own view). Each on a fresh copy of the table (state JSON), answering
    page after page while the same player is asked. Also: save/load with the question open (replay + load_payload)."""
    from app.game import bot as appbot, clock_defaults, dummy
    d0 = t.decision()
    if d0 is None:
        rec.note(f"[{label}] no question open")
        return
    who = decider_of(t.st, d0)
    out = {"question": f"{d0.kind} {len(d0.options)} opts min {d0.min_choices} max {d0.max_choices}: {(d0.prompt or '')[:120]}"}
    try:
        out["roundtrip_s"] = round(t.roundtrip(), 2)
    except Exception as exc:  # noqa: BLE001
        out["roundtrip"] = f"FAILED {type(exc).__name__}: {str(exc)[:300]}"
    makers = {
        "clock": lambda s: clock_defaults.answers(s.state, who, cards),
        "dummy": lambda s: dummy.answers(s.state.rules.decision, state=s.state, info=cards),
        "bot": lambda s: [p for p in appbot.decide(appbot.observe(s.state, who, cards), cards, {}) if p.get("type") != "pass_priority"],
    }
    for name, mk in makers.items():
        s2 = t.reload_state()
        pages, res, a = 0, "answered", time.perf_counter()
        try:
            while pages < max_pages:
                d = s2.state.rules.decision
                if d is None or decider_of(s2.state, d) != who:
                    break
                ok, last = False, None
                for p in mk(s2)[:8]:
                    try:
                        s2.perform(who, p)
                        ok = True
                        break
                    except ActionError as exc:
                        last = exc
                if not ok:
                    res = f"NO ANSWER ACCEPTED on page {pages + 1} ({d.kind} {len(d.options)} opts min {d.min_choices} max {d.max_choices}): {last}"
                    break
                pages += 1
            else:
                res = f"still asking after {max_pages} answers"
        except Exception as exc:  # noqa: BLE001
            res = f"EXCEPTION {type(exc).__name__}: {str(exc)[:300]}"
        out[name] = f"{res}; {pages} answers; {time.perf_counter() - a:.2f}s"
    rec.d.setdefault("answerers", {})[label] = out
    rec.note(f"[{label}]", out)
    return out


def try_repeat(t, r, count, times, label="repeat", **kw):
    a = time.perf_counter()
    try:
        t.act("p1", type="repeat_sequence", count=count, times=times, **kw)
        dt = time.perf_counter() - a
        r.note(f"{label} x{times} (count {count}): {dt:.2f}s; log:", t.log_tail(1))
        r.d["timings"][f"{label}_s"] = round(dt, 2)
        return True
    except Exception as exc:  # noqa: BLE001
        r.note(f"{label} refused/failed after {time.perf_counter() - a:.2f}s:", type(exc).__name__, str(exc)[:300])
        r.d.setdefault("repeat_refused", []).append(str(exc)[:300])
        return False


def tokens(t, name=None, pid="p1"):
    return sum(c.quantity for c in t.st.cards.values() if c.is_token and c.controller == pid and c.zone.endswith(":battlefield")
               and (name is None or c.name == name))


def objects(t):
    return len(t.st.cards)


