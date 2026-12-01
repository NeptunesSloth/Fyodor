"""Big Scapeshift turn: N Forests, Scute Swarm, [Elesh Norn], cast Avenger of Zendikar + Mossborn Hydra, then Scapeshift N.
Times each pass_priority; reports 'too many steps' failures. usage: t4_big.py N [elesh] [noavenger] [nohydra]"""
from lcommon import *
N = int(sys.argv[1]); E = "elesh" in sys.argv
b = [(N, "Forest"), "Scute Swarm"] + (["Elesh Norn, Mother of Machines"] if E else [])
hand = ["Scapeshift", "Plains"] + ([] if "noavenger" in sys.argv else ["Avenger of Zendikar"]) + ([] if "nohydra" in sys.argv else ["Mossborn Hydra"])
t = ltable({"battlefield": b, "hand": hand, "library": [(N + 2, "Mountain")]})
t.mana(G=20)
for c in hand[2:]:
    t.cast(c); settle(t)
print("plants", tokens(t, "Plant"), "swarms", tokens(t, "Scute Swarm") + 1)
def ch(t, d):
    p = d.prompt or ""
    if re.search(r"sacrifice", p, re.I): return {"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options if "Forest" in (t.st.cards[o.card_id].name if o.card_id in t.st.cards else o.label)][:d.max_choices]}
    if re.search(r"search", p, re.I):
        return {"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options if "Mountain" in (t.st.cards[o.card_id].name if o.card_id in t.st.cards else o.label)][:d.max_choices]}
    return None
T0 = time.perf_counter(); t.cast("Scapeshift")
passes = []; fails = 0
for g in range(5000):
    d = t.decision()
    if d is not None:
        a = time.perf_counter(); p = ch(t, d)
        if p: t.s.perform(decider_of(t.st, d), p)
        else: t.answer_default(d)
        dt = time.perf_counter() - a
        if dt > 1: print(f"  answer {d.kind} {len(d.options)} opts took {dt:.2f}s")
        continue
    if not t.zone(None, "stack"): break
    a = time.perf_counter(); n0 = len(t.zone(None, "stack"))
    try:
        t.act(t.st.rules.priority, type="pass_priority")
    except Exception as e:
        fails += 1; print(f"  pass FAILED after {time.perf_counter()-a:.2f}s (stack {n0}, top {stack(t)[-1:]}): {e}")
        if fails > 2: break
        continue
    passes.append((time.perf_counter() - a, n0, len(t.zone(None, "stack"))))
tot = time.perf_counter() - T0
slow = sorted(passes, reverse=True)[:5]
print(f"Scapeshift total {tot:.2f}s, passes {len(passes)}, slowest {[(round(a,2),b,c) for a,b,c in slow]}")
print("swarms", tokens(t, "Scute Swarm"), "plants", tokens(t, "Plant"), "lives", lives(t), "objects", objects(t))
print("hydra", [c.counters for c in t.st.cards.values() if c.name == "Mossborn Hydra"], "plant ctr", [c.counters for c in t.st.cards.values() if c.name == "Plant" and c.zone.endswith("battlefield")][:2])
print("log", t.log_tail(3)); print("errors", errs()[:3])
a = time.perf_counter(); play_land(t, "Plains"); settle(t); print(f"one more land: {time.perf_counter()-a:.2f}s swarms {tokens(t, 'Scute Swarm')} objects {objects(t)} token stacks {sum(1 for c in t.st.cards.values() if c.name=='Scute Swarm' and c.is_token)}")
a = time.perf_counter(); print("roundtrip", round(t.roundtrip(), 2))
