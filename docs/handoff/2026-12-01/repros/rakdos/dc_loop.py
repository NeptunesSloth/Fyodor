"""Dualcaster Mage + Twinflame / Molten Duplication. usage: dc_loop.py [Twinflame|Molten Duplication] [extra board cards comma-sep] [N repeat]"""
from common import *
SPELL = sys.argv[1] if len(sys.argv) > 1 else "Twinflame"
EXTRA = [x for x in (sys.argv[2].split(",") if len(sys.argv) > 2 and sys.argv[2] else [])]
REP = int(sys.argv[3]) if len(sys.argv) > 3 else 25
t = table({"battlefield": [(5, "Mountain"), (2, "Swamp"), "Hexing Squelcher"] + EXTRA, "hand": [SPELL, "Dualcaster Mage", "Grapeshot"]})
first = t.id("Hexing Squelcher")
t.act("p1", type="set_prefs", hold_priority=True)
t.cast(SPELL)
d = show(t, "cast"); t.s.perform("p1", pick(t, d, "Hexing"))
print("after cast:", stack(t), "prio", t.st.rules.priority, "castable:", [t.st.cards[c].name for c in t.hints()["castable"]] if t.hints().get("castable") is not None else t.hints())
dc = t.cast("Dualcaster Mage")
if "nohold" in sys.argv: t.act("p1", type="set_prefs", hold_priority=False)
used = set()
def ch(t, d):
    pr = d.prompt or ""
    if re.search(r"choose a target", pr):
        return pick(t, d, SPELL)
    if re.search(r"keep its target or choose a new", pr):
        # newest Dualcaster object not yet used
        opts = [o for o in d.options if o.card_id and o.card_id in t.st.cards and t.st.cards[o.card_id].name == "Dualcaster Mage" and o.id not in used]
        if opts:
            used.add(opts[-1].id)
            return {"type": "choose", "decision_id": d.id, "option_ids": [opts[-1].id]}
        return {"type": "choose", "decision_id": d.id, "option_ids": ["keep"]}
    return None
LIMIT = [6]
def dcs():
    return len([c for c in t.st.cards.values() if c.name == "Dualcaster Mage" and c.zone == "p1:battlefield"])
steps = []
a = time.perf_counter()
n = 0
while n < 400:
    n += 1
    d = t.decision()
    if d is None:
        if not t.zone(None, "stack"): break
        if t.st.rules.priority == "p1" and dcs() >= LIMIT[0]: break
        steps.append("pass:" + t.st.rules.priority)
        t.act(t.st.rules.priority, type="pass_priority"); continue
    if dcs() >= LIMIT[0] and re.search("keep its target", d.prompt or ""):
        break
    p = ch(t, d)
    steps.append("choose:" + (d.prompt or "")[:30])
    if p: t.s.perform(decider_of(t.st, d), p)
    else: show(t, "unexpected"); t.answer_default(d)
dt = time.perf_counter() - a
print(f"by hand: {dcs()} Dualcasters in {dt:.2f}s; steps", steps[:30])
print("stack", stack(t), "decision", (t.decision().prompt if t.decision() else None))
rec = t.st.rules.recent.get("p1", [])
print("recent intents:", [ (p["type"], p.get("option_ids")) for p in rec[-8:]])
print("repeatable labels:", t.view()["rules"]["repeatable"][-6:])
for k in (2, 3, 4):
    if try_repeat.__name__:
        class R:  # minimal rec
            d = {"timings": {}}
            def note(self, *x): print("   ", *x)
        ok = try_repeat(t, R(), k, REP, label=f"repeat k={k}")
        if ok: break
print("Dualcasters now", dcs(), "objects", objects(t), "errors", errs()[:3])
