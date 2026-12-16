"""Loop D: Niv-Mizzet, Parun + Curiosity / Ophidian Eye / Tandem Lookout / Niv-Mizzet, Visionary (draw -> ping -> draw).
usage: niv.py ENABLER HAND_ITERS REPEATS [ojer] [prodigy] [life=N] [lib=N] [exitself]"""
from vcommon import *
EN = sys.argv[1]; NH = int(sys.argv[2]); REPS = [int(x) for x in sys.argv[3].split(",") if x]; FL = sys.argv[4:]
LIFE = int(next((f[5:] for f in FL if f.startswith("life=")), "40")); LIB = int(next((f[4:] for f in FL if f.startswith("lib=")), "60"))
bf = [(6, "Island"), (6, "Mountain"), "Niv-Mizzet, Parun"] + (["Ojer Axonil, Deepest Might"] if "ojer" in FL else []) + (["Harmonic Prodigy"] if "prodigy" in FL else [])
hand = ["Opt", "Gitaxian Probe"]
if EN == "visionary": bf.append("Niv-Mizzet, Visionary")
else: hand.append({"curiosity": "Curiosity", "eye": "Ophidian Eye", "lookout": "Tandem Lookout"}[EN])
t = vtable({"battlefield": bf, "hand": hand, "filler_n": LIB}, life=LIFE)
niv = t.id("Niv-Mizzet, Parun", "p1", "battlefield")
seen = set()
TGT = ["p2"]
def ch(t, d):
    key = (d.kind, re.sub(r"[0-9a-f]{8,}|\d+", "", d.prompt or "")[:60])
    if key not in seen: seen.add(key); show(t, "ask")
    if d.kind == "order": return order_always(t, d)
    p = d.prompt or ""
    if re.search(r"pair|soulbond", p, re.I): return pick(t, d, r"Niv-Mizzet, Parun|yes")
    if re.search(r"draw", p, re.I) and {"yes", "no"} <= {o.id for o in d.options}: return {"type": "choose", "decision_id": d.id, "option_ids": ["yes"]}
    if re.search(r"target|damage", p, re.I):
        # spread over living opponents
        alive = [q for q in ("p2", "p3", "p4") if t.life(q) > 0 and q not in t.st.rules.lost]
        want = TGT[0] if TGT[0] != "auto" else (alive[0] if alive else "p1")
        o = [o.id for o in d.options if o.id == want]
        if o: return {"type": "choose", "decision_id": d.id, "option_ids": o}
    return None
t.act("p1", type="set_prefs", auto_target=False)
if EN != "visionary":
    nm = {"curiosity": "Curiosity", "eye": "Ophidian Eye", "lookout": "Tandem Lookout"}[EN]
    t.cast(nm)
    settle_to(t, lambda t: False, chooser=rules((r"enchant|target", "Niv-Mizzet, Parun"), fallback=ch))
    print(nm, "now", [t.st.cards[c].zone for c in t.ids(nm, "p1")], "attached", getattr(t.st.cards[t.id(nm, 'p1')], 'attached_to', None))
print("lives", lives(t), "hand", len(t.zone("p1", "hand")), "library", len(t.zone("p1", "library")))
# start: cast Opt; answer by hand NH questions of the loop
TGT[0] = "auto"
t.act("p1", type="set_prefs", hold_priority=False)
a = time.perf_counter()
t.cast("Opt")
answers = 0; per = []
while answers < NH:
    d = t.decision()
    if d is None:
        if not t.zone(None, "stack"): break
        t.act(t.st.rules.priority, type="pass_priority"); continue
    b = time.perf_counter()
    p = ch(t, d)
    if p is None: t.answer_default(d)
    else: t.s.perform(decider_of(t.st, d), p)
    per.append(time.perf_counter() - b); answers += 1
print(f"by hand {answers} answers in {time.perf_counter()-a:.2f}s (avg {sum(per)/max(1,len(per)):.3f}s) lives", lives(t), "library", len(t.zone("p1", "library")), "hand", len(t.zone("p1", "hand")), "stack", stack(t)[-4:])
d = t.decision(); print("open question:", d and (d.kind, d.prompt[:100], [o.id for o in d.options][:8]))
labels = t.view()["rules"]["repeatable"]; print("labels tail", labels[-6:])
n = len(labels); k = next((L for L in range(1, min(30, n // 2) + 1) if labels[n-L:] == labels[n-2*L:n-L]), None)
print("period k", k)
for R in REPS:
    if not k: break
    a = time.perf_counter()
    try: t.act("p1", type="repeat_sequence", count=k, times=R)
    except Exception as e: print("repeat refused:", e)
    dt = time.perf_counter() - a
    print(f"repeat x{R} (k={k}): {dt:.2f}s log", t.log_tail(1), "lives", lives(t), "library", len(t.zone("p1", "library")), "winner", t.st.rules.winner, "lost", list(t.st.rules.lost or []), "errors", errs()[:2])
    if t.st.rules.winner: break
d = t.decision(); print("open question after repeat:", d and (d.kind, d.prompt[:100], [o.id for o in d.options][:8]))
if "exitself" in FL and t.st.rules.winner is None:
    # stop: decline the may-draw, or (mandatory draw) aim Niv's ping at a non-opponent
    def stopper(t, d):
        if d.kind == "order": return order_always(t, d)
        ids = {o.id for o in d.options}
        if {"yes", "no"} <= ids and re.search("draw", d.prompt or "", re.I): return {"type": "choose", "decision_id": d.id, "option_ids": ["no"]}
        if re.search(r"target|damage", d.prompt or "", re.I):
            show(t, "exit-target")
            o = [o.id for o in d.options if (o.card_id and t.st.cards.get(o.card_id) and t.st.cards[o.card_id].name in ("Harmonic Prodigy", "Ojer Axonil, Deepest Might")) ] or [o.id for o in d.options if o.id == "p1"]
            if o: return {"type": "choose", "decision_id": d.id, "option_ids": o[:1]}
        return None
    n = settle_to(t, lambda t: not t.zone(None, "stack"), chooser=stopper, limit=300)
    print("exit after", n, "steps: stack", stack(t), "lives", lives(t), "library", len(t.zone("p1", "library")), "log", t.log_tail(3))
print(f"roundtrip {t.roundtrip():.2f}s errors", errs()[:2])
