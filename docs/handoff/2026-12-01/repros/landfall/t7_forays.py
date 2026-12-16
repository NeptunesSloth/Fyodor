"""Lotus Cobra + Perilous Forays + Omnath, Locus of Rage: {1}, sac Elemental -> fetch basic-type land (Cobra pays the {1}),
Rage: 3 dmg; landfall: new 5/5 Elemental + Omnath LoC counting. Bounded by lands in library. Then Repeat. usage: t7_forays.py K TIMES"""
from lcommon import *
K = int(sys.argv[1]) if len(sys.argv) > 1 else 0; TIMES = int(sys.argv[2]) if len(sys.argv) > 2 else 10
t = ltable({"battlefield": [(4, "Plains"), "Lotus Cobra", "Perilous Forays", "Omnath, Locus of Rage"], "hand": ["Forest"], "library": [(12, "Mountain")]})
def ch(t, d):
    if re.search(r"sacrific", d.prompt or "", re.I): return pick(t, d, r"Elemental")
    if re.search(r"search", d.prompt or "", re.I): return pick(t, d, r"Mountain")
    if re.search(r"target|damage", d.prompt or "", re.I): return pick(t, d, r"p2|Bob")
    if d.kind == "choose_one" and re.search(r"mana", d.prompt or "", re.I): return pick(t, d, r"^\{R\}$|R")
    return None
play_land(t, "Forest"); settle(t, chooser=ch)
print("after land: elementals", tokens(t, "Elemental"), "lives", lives(t), "pool", poolsum(t))
def one(i):
    pf = t.id("Perilous Forays", "p1", "battlefield")
    t.activate(pf, r"Sacrifice")
    settle(t, chooser=ch)
for i in range(3):
    one(i); print(f"iter {i+1}: elementals {tokens(t,'Elemental')} lives {lives(t)} pool {poolsum(t)} lib Mountains {len(t.ids('Mountain','p1','library'))}")
print("recent", [p["type"] for p in t.st.rules.recent["p1"][-16:]]); print("repeatable", t.view()["rules"].get("repeatable"))
if K:
    a = time.perf_counter()
    try: t.act("p1", type="repeat_sequence", count=K, times=TIMES); print(f"repeat ok {time.perf_counter()-a:.2f}s")
    except Exception as e: print(f"repeat refused {time.perf_counter()-a:.2f}s:", e)
    print(f"after repeat: elementals {tokens(t,'Elemental')} lives {lives(t)} pool {poolsum(t)} lib Mountains {len(t.ids('Mountain','p1','library'))} stack {stack(t)} dec {t.decision() and t.decision().prompt[:80]}")
    print("log", t.log_tail(3))
print("errors", errs()[:3])
