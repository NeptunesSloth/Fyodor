"""Amulet of Vigor + Selesnya Sanctuary replay loop with extra land drops (Azusa +2, Exploration +1, Mina and Denn +1 = 5 drops),
Omnath 1st/2nd/3rd counting, tapping the untapped Sanctuary before its bounce resolves, then Repeat for the rest."""
from lcommon import *
t = ltable({"battlefield": [(3, "Plains"), "Amulet of Vigor", "Azusa, Lost but Seeking", "Exploration", "Mina and Denn, Wildborn"], "hand": ["Selesnya Sanctuary"]})
def ordr(t, d):
    if d.kind == "order":  # first picked resolves last: bounce first, then Omnath, then Amulet (resolves first)
        ids = [o.id for o in d.options]; lab = {o.id: o.label for o in d.options}
        ids.sort(key=lambda i: 0 if "Sanctuary" in lab[i] else (1 if "Omnath" in lab[i] else 2))
        return {"type": "choose", "decision_id": d.id, "option_ids": ids}
    if re.search(r"return", d.prompt or "", re.I): return pick(t, d, "Selesnya Sanctuary")
    return None
t.act("p1", type="set_prefs", hold_priority=True, **({"full_control": True} if "full" in sys.argv else {}))
def one(i):
    ss = t.id("Selesnya Sanctuary", "p1", "hand")
    play_land(t, ss)
    d = t.decision(); t.s.perform("p1", ordr(t, d))
    # pass until only the bounce trigger is left
    print("   stack after order", stack(t), "prio", t.st.rules.priority)
    while len(t.zone(None, "stack")) > 1:
        t.act("p1", type="pass_priority"); print("   pass -> stack", stack(t), "dec", bool(t.decision()), "prio", t.st.rules.priority)
        while t.decision():
            p = ordr(t, t.decision())
            if p: t.s.perform("p1", p)
            else: t.answer_default()
    print("   stack before tap", stack(t), "dec", t.decision())
    tapped = t.st.cards[ss].tapped
    if not tapped:
        t.activate(ss, r"\{G\}\{W\}|Add")
    t.act("p1", type="pass_priority")
    while t.decision(): 
        p = ordr(t, t.decision()); 
        if p: t.s.perform("p1", p)
        else: t.answer_default()
    print(f"iter {i+1}: untapped before bounce={not tapped} lives {lives(t)} pool {poolsum(t)} sanct in hand {bool(t.ids('Selesnya Sanctuary','p1','hand'))}")
for i in range(2): one(i)
rec = t.st.rules.recent["p1"]; print("recent", [p["type"] for p in rec[-12:]])
K = int(next((a[2:] for a in sys.argv if a.startswith("k=")), "0"))
if K:
    a = time.perf_counter()
    try:
        t.act("p1", type="repeat_sequence", count=K, times=5); print(f"repeat ok {time.perf_counter()-a:.2f}s")
    except Exception as e: print("repeat refused:", e)
    print("after repeat: lives", lives(t), "pool", poolsum(t), "sanct", t.st.cards[t.ids('Selesnya Sanctuary')[0]].zone, "stack", stack(t), "dec", t.decision() and t.decision().prompt[:80])
    print("log", t.log_tail(4))
else:
    for i in range(2, 4):
        try: one(i)
        except Exception as e: print("iter", i+1, "stopped:", e); break
print("view repeatable", t.view()["rules"].get("repeatable"))
print("errors", errs()[:3])
