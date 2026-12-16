"""Does a big floating mana pool slow every action? Reiterate+Seething Song (Ruby+Helm), Repeat x20 with an empty pool vs 400 floating R.
usage: perf_pool.py FLOAT [profile]"""
from vcommon import *
import cProfile, pstats
FLOAT = int(sys.argv[1])
t = vtable({"battlefield": [(5, "Island"), (5, "Mountain"), "Ruby Medallion", "Helm of Awakening"], "hand": ["Seething Song", "Reiterate"]}, life=1000)
if FLOAT: t.mana("p1", R=FLOAT)
t.act("p1", type="set_prefs", hold_priority=True)
t.cast("Seething Song"); ss = t.ids("Seething Song", "p1", "stack")[0]
settle_to(t, lambda t: t.zone(None, "stack") == [ss], chooser=order_always)
t.act("p1", type="set_prefs", hold_priority=False)
def once(i):
    t.act("p1", type="cast_spell", card_id=t.id("Reiterate", "p1", "hand"), buyback=True, targets=[ss])
    settle_to(t, lambda t: t.zone(None, "stack") == [ss], chooser=order_always)
per = timed(once, 3); print("by hand", [round(x, 3) for x in per], "pool units", poolsum(t))
a = time.perf_counter()
pr = cProfile.Profile() if "profile" in sys.argv else None
if pr: pr.enable()
rec = t.st.rules.recent["p1"]; k = next(i for i in range(1, len(rec)+1) if rec[-i]["type"] == "cast_spell"); print("k", k, [p["type"] for p in rec[-k:]])
t.act("p1", type="repeat_sequence", count=k, times=20)
if pr: pr.disable()
print(f"repeat x20 with {FLOAT} floating: {time.perf_counter()-a:.2f}s", t.log_tail(1), "pool units", poolsum(t))
a = time.perf_counter(); t.act("p1", type="pass_priority") if False else None
if pr: pstats.Stats(pr).print_callers("to_json")
