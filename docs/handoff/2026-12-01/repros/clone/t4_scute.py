"""Scute Swarm + Adrix with 6+ lands: each landfall triples the swarm count (each swarm makes a copy, doubled). Times each landfall."""
from ccommon import *
t = ctable({"battlefield": [(6, "Forest"), (6, "Island"), "Scute Swarm"], "hand": ["Forest", "Rampant Growth", "Farseek", "Three Visits", "Cultivate", "Kodama's Reach", "Craterhoof Behemoth", "Relm's Sketching"], "filler": "Forest", "filler_n": 40})
t.act("p1", type="set_prefs", hold_priority=True)
VERB = [True]
def swarms(): return sum((t.st.cards[c].quantity or 1) for c in t.zone("p1","battlefield") if ch(t,c).name=="Scute Swarm")
def ch_auto(tt, d):
    if d.kind == "order":
        return {"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options][:d.max_choices], "remember": "always_order"}
    labs = [(o.label or "") + " " + (tt.st.cards[o.card_id].name if o.card_id and o.card_id in tt.st.cards else "") for o in d.options]
    if VERB[0]: print("   Q", d.kind, (d.prompt or "")[:110], labs[:4], d.min_choices, d.max_choices)
    ids = [o.id for o, l in zip(d.options, labs) if re.search("Forest|Island", l)][:max(d.max_choices, 1)]
    if ids and re.search("search|choose|put", d.prompt or "", re.I):
        return {"type": "choose", "decision_id": d.id, "option_ids": ids}
    return None
steps = [("play", "Forest"), ("cast", "Rampant Growth"), ("cast", "Farseek"), ("cast", "Three Visits"), ("cast", "Cultivate"), ("cast", "Kodama's Reach")]
for kind, nm in steps:
    a = time.perf_counter()
    t.mana(G=6)
    if kind == "play":
        t.act("p1", type="play_land", card_id=t.id(nm, "p1", "hand"))
    else:
        t.cast(nm)
    go(t, ch_auto, limit=200000)
    dt = time.perf_counter() - a
    print(f"{nm}: swarms={swarms()} objects={objects(t)} {dt:.2f}s", flush=True)
    print("  errs", errs()[:2])
    VERB[0] = swarms() < 10
a = time.perf_counter(); v = t.view("p1"); print(f"view {time.perf_counter()-a:.2f}s")
print("roundtrip", round(t.roundtrip(), 2))
t.act("p1", type="set_prefs", hold_priority=True)
t.mana(G=8)
a = time.perf_counter(); t.cast("Craterhoof Behemoth"); go(t, ch_auto, limit=200000); print(f"hoof cast+resolve {time.perf_counter()-a:.2f}s")
sw = [c for c in t.zone("p1", "battlefield") if ch(t, c).name == "Scute Swarm"]
print(" swarm sample", desc(t, sw[-1]), "hoof on bf", "Craterhoof Behemoth" in bf(t))
print(" log", t.log_tail(4))
# -- bigger: Relm's Sketching on a land: 2 land tokens (Adrix) -> 2 landfalls -> x9
t.act("p1", type="set_prefs", hold_priority=True)
t.mana(U=4)
a = time.perf_counter()
t.act("p1", type="cast_spell", card_id=t.id("Relm's Sketching", "p1", "hand"), targets=[t.id("Island", "p1", "battlefield")])
go(t, ch_auto, limit=400000)
print(f"Relm's Sketching: swarms={swarms()} (expect {243*9}) objects={objects(t)} {time.perf_counter()-a:.2f}s errs {errs()[:2]}", flush=True)
a = time.perf_counter(); v = t.view("p1"); print(f"view {time.perf_counter()-a:.2f}s")
a = time.perf_counter(); t.act("p1", type="pass_priority"); print(f"one pass_priority {time.perf_counter()-a:.2f}s phase {t.st.turn.phase}")
d = t.decision(); print(" decision", d.kind if d else None, len(d.options) if d else None)
if d is not None and d.kind == "declare_attackers":
    a = time.perf_counter()
    t.s.perform("p1", {"type": "declare_attackers", "attackers": [{"attacker": o.id[2:], "target": "p2"} for o in d.options if o.id.startswith("a:")]}) if False else t.answer_default(d)
    print(f" declare (default) {time.perf_counter()-a:.2f}s")
print("roundtrip", round(t.roundtrip(), 2))
