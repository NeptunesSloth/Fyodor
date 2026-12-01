"""Scute Swarm growth + Scapeshift mass landfall + Avenger plants + Mossborn Hydra. usage: t3_scute.py N_LANDS_FOR_SCAPESHIFT [elesh] [avenger]"""
from lcommon import *
N = int(sys.argv[1]); E = "elesh" in sys.argv; AV = "avenger" in sys.argv
b = [(N, "Forest"), "Scute Swarm"] + (["Elesh Norn, Mother of Machines"] if E else []) + (["Avenger of Zendikar"] if AV else [])
t = ltable({"battlefield": b, "hand": ["Mossborn Hydra", "Scapeshift", "Plains", "Island"], "library": [(N + 1, "Mountain"), (8, "Island")]})
if AV:
    # Avenger was put in directly: no plants. make them by flickering Avenger
    av = t.id("Avenger of Zendikar", "p1", "battlefield"); t.act("p1", type="move", card_ids=[av], to={"zone":"hand","player":"p1"}); av=t.id("Avenger of Zendikar","p1","hand")
    t.act("p1", type="move", card_ids=[av], to={"zone":"battlefield","player":"p1"}); settle(t)
print("plants", tokens(t, "Plant"), "swarm", len(t.ids("Scute Swarm", "p1", "battlefield")) + tokens(t,"Scute Swarm"))
def cnt(): return tokens(t, "Scute Swarm")
t.mana(G=3); t.cast("Mossborn Hydra"); settle(t); hy = t.id("Mossborn Hydra", "p1", "battlefield"); print("hydra", t.st.cards[hy].counters)
for i, ln in enumerate(["Plains", "Island"]):
    a = time.perf_counter(); play_land(t, ln); settle(t); print(f"land {ln}: swarm tokens {cnt()} hydra {t.st.cards[hy].counters} ({time.perf_counter()-a:.2f}s) objects {objects(t)}")
    if i == 0:
        t.st.rules  # next land needs extra drop
        try: pass
        except: pass
    break
t.mana(G=4)
qs = []
def ch(t, d):
    if d.kind == "order": qs.append(len(d.options)); return None
    p = d.prompt or ""
    if re.search(r"sacrifice", p, re.I): return {"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options if "Forest" in (t.st.cards[o.card_id].name if o.card_id in t.st.cards else o.label)][:d.max_choices]}
    if re.search(r"search|basic|land card", p, re.I) and d.max_choices > 1: 
        return {"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options if "Mountain" in (t.st.cards[o.card_id].name if o.card_id in t.st.cards else o.label)][:d.max_choices]}
    return None
a = time.perf_counter()
t.cast("Scapeshift")
try:
    settle(t, chooser=ch, limit=50000)
except Exception as e: print("settle err", e); show(t, "stuck")
print(f"Scapeshift: {time.perf_counter()-a:.2f}s; order prompt sizes {qs[:5]}; swarm tokens {cnt()} hydra {t.st.cards[hy].counters} lives {lives(t)} objects {objects(t)} lands {sum(1 for n in bf(t) if n in ('Forest','Mountain','Plains','Island'))}")
if AV: print("plant counters sample", [c.counters for c in t.st.cards.values() if c.name=="Plant" and c.zone.endswith("battlefield")][:3])
print("log", t.log_tail(3)); print("errors", errs()[:3])
a=time.perf_counter(); 
try: print("roundtrip", round(t.roundtrip(),2))
except Exception as e: print("roundtrip FAIL", e)
