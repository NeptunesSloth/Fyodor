"""Dualcaster Mage + Twinflame/Molten Duplication full run: Kuja cast, entry with hold priority, N tokens, exit, attack, end step, roundtrip.
usage: dc_full.py SPELL N [extra,board,cards] [flags: autotarget]"""
from common import *
SPELL = sys.argv[1]; N = int(sys.argv[2])
EXTRA = [x for x in sys.argv[3].split(",") if x] if len(sys.argv) > 3 else []
FLAGS = sys.argv[4:] 
t = table({"battlefield": [(7, "Mountain"), (3, "Swamp"), "Hexing Squelcher"] + EXTRA, "hand": [SPELL, "Dualcaster Mage", "Grapeshot"] + (["Roaming Throne"] if "throne" in FLAGS else [])})
t.cast(KUJA); t.resolve()
if "throne" in FLAGS:
    t.mana("p1", C=4); t.cast("Roaming Throne")
    def thr(t, d):
        pass
        if d.options and any("Wizard" == (o.label or "") for o in d.options): return {"type": "choose", "decision_id": d.id, "option_ids": [next(o.id for o in d.options if o.label == "Wizard")]}
        return {"type": "choose", "decision_id": d.id, "option_ids": [], "name": "Wizard"} if "type" in (d.prompt or "").lower() else None
    t.resolve(thr); print("throne log", t.log_tail(3))
print("Kuja on bf:", bool(t.ids(KUJA, "p1", "battlefield")), "pool", pool(t))
if "autotarget" in FLAGS: t.act("p1", type="set_prefs", auto_target=True)
t.act("p1", type="set_prefs", hold_priority=True)
t.cast(SPELL)
d = t.decision(); t.s.perform("p1", pick(t, d, "Hexing"))
assert SPELL in stack(t), stack(t)
print("respond window: castable", [t.st.cards[c].name for c in t.hints().get("castable", [])])
t.cast("Dualcaster Mage")
t.act("p1", type="set_prefs", hold_priority=False)
def dcs(): return [c.id for c in t.st.cards.values() if c.name == "Dualcaster Mage" and c.zone == "p1:battlefield"]
used, asked = set(), {"target": 0, "copy": 0, "other": []}
STOP = [False]
def ch(t, d):
    pr = d.prompt or ""
    if re.search(r"Dualcaster Mage: choose a target", pr):
        asked["target"] += 1
        return pick(t, d, SPELL)
    if re.search(r"keep its target or choose a new", pr):
        asked["copy"] += 1
        if STOP[0]:
            return {"type": "choose", "decision_id": d.id, "option_ids": ["keep"]}
        opts = [o for o in d.options if o.card_id in t.st.cards and t.st.cards[o.card_id].name == "Dualcaster Mage" and o.id not in used]
        used.add(opts[-1].id)
        return {"type": "choose", "decision_id": d.id, "option_ids": [opts[-1].id]}
    asked["other"].append(pr[:80])
    return None
per, last, a0 = [], time.perf_counter(), time.perf_counter()
def stop(t):
    global last
    n = len(dcs())
    if n > len(per):
        now = time.perf_counter(); per.append(now - last); last = now
    if n >= N: STOP[0] = True
    return False
t.resolve(ch, stop=stop)
print(f"tokens loop: {len(dcs())} Dualcasters in {time.perf_counter()-a0:.2f}s; first5 {[round(x,3) for x in per[:5]]} last5 {[round(x,3) for x in per[-5:]]}")
print("asked", {k: (v if k != 'other' else v[:5]) for k, v in asked.items()}, "stack", stack(t), "log", t.log_tail(3))
toks = [c for c in dcs() if t.st.cards[c].is_token]
print("Squelchers", len(t.ids("Hexing Squelcher", "p1", "battlefield")), "DC tokens", len(toks), "haste-ish summoning sick list:", len(t.hints().get("summoning_sick", [])))
print("Wizard count", sum(1 for c in t.st.cards.values() if c.zone == "p1:battlefield" and "Wizard" in (cards.resolve(c.name) or {}).get("type_line", "")))
# Grapeshot with the remaining mana? (pool)
print("pool before combat", pool(t), "lives", lives(t))
# combat
t.act("p1", type="pass_priority")
for _ in range(40):
    d = t.decision()
    if d is not None and d.kind == "declare_attackers":
        att = [o.id[2:] for o in d.options if o.id.startswith("a:")]
        names = {}
        for x in att: names[t.st.cards[x].name] = names.get(t.st.cards[x].name, 0) + 1
        print("attack options", names)
        tgts = ["p2", "p3", "p4"]
        t.act("p1", type="declare_attackers", attackers=[{"card_id": x, "target": tgts[i % 3]} for i, x in enumerate(att)])
        break
    if d is not None: t.answer_default(d); continue
    t.act(t.st.rules.priority, type="pass_priority")
a = time.perf_counter()
for _ in range(200):
    if t.st.turn.phase not in ("combat",) : break
    d = t.decision()
    if d is not None:
        if d.kind == "declare_blockers": t.act(d.player, type="declare_blockers", blocks=[])
        else: t.answer_default(d)
        continue
    t.act(t.st.rules.priority, type="pass_priority")
print(f"combat {time.perf_counter()-a:.2f}s lives", lives(t), "lost", list(t.st.rules.lost), "winner", t.st.rules.winner)
# end step
if t.st.rules.winner is None:
    a = time.perf_counter(); orders = []
    for _ in range(400):
        if t.st.turn.active_player != "p1" or t.st.turn.phase == "ending" and t.st.turn.step == "cleanup": break
        d = t.decision()
        if d is not None:
            orders.append(f"{d.kind}:{len(d.options)}:{(d.prompt or '')[:60]}"); 
            if d.kind == "order":
                kuja = [o.id for o in d.options if "Kuja" in (o.label or "")]
                rest = [o.id for o in d.options if o.id not in kuja]
                try: t.choose(rest + kuja)  # Kuja last listed = ? try resolve first
                except Exception as e: print("order choose failed", e); t.answer_default(d)
            else: t.answer_default(d)
            continue
        t.act(t.st.rules.priority, type="pass_priority")
    print(f"end step {time.perf_counter()-a:.2f}s; decisions", orders[:6], "...", len(orders))
    print("after end: turn", t.st.turn.number, t.st.turn.active_player, t.st.turn.phase, "DC on bf", len(dcs()), "Kuja", [t.st.cards[c].name for c in t.ids(KUJA, "p1", "battlefield")],
          "wizard tokens", tokens(t), "transformed?", [getattr(t.st.cards[c], 'face', None) for c in t.ids(KUJA, "p1")], "log", t.log_tail(6))
print("errors", errs()[:3])
a = time.perf_counter()
try: print("roundtrip", round(t.roundtrip(), 2), "s")
except Exception as e: print("ROUNDTRIP FAILED", type(e).__name__, str(e)[:400])
