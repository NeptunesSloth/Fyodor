"""Paying a spell with many Treasures: cost per cast vs Treasure count. Brass's Bounty with N Islands -> N Treasures, then tap out the
lands and cast Opt / Reiterate paid from Treasures (auto payer). usage: repro_treasure.py N [profile]"""
from vcommon import *
import cProfile, pstats
N = int(sys.argv[1])
t = vtable({"battlefield": [(N, "Island")], "hand": ["Brass's Bounty", "Opt", "Opt", "Seething Song"], "filler_n": 20}, vivi=False)
t.mana("p1", R=7)
a = time.perf_counter(); t.cast("Brass's Bounty"); settle_to(t, lambda t: not t.zone(None, "stack"), chooser=order_always)
print(f"Bounty {time.perf_counter()-a:.2f}s treasures", treasures(t))
t.act("p1", type="tap", card_ids=t.ids("Island", "p1", "battlefield"), tapped=True) if False else None
for c in t.ids("Island", "p1", "battlefield"):
    if not t.st.cards[c].tapped:
        t.activate(c, 0)
print("pool", poolsum(t)); t.act("p1", type="pass_priority") if False else None
# empty the pool: move to... just cast with pool spent: use pool on Seething Song first? simpler: drain by casting nothing; pool empties at step end
n = 0
while t.st.turn.phase == "main1" and n < 5:
    n += 1; t.act("p1", type="pass_priority")
    while t.decision(): t.answer_default()
print("phase", t.st.turn.phase, "pool", poolsum(t))
pr = cProfile.Profile() if "profile" in sys.argv else None
a = time.perf_counter()
if pr: pr.enable()
t.cast(t.ids("Opt", "p1", "hand")[0])
if pr: pr.disable()
print(f"Opt cast paid from Treasures: {time.perf_counter()-a:.2f}s treasures left", treasures(t), "decision", t.decision() and t.decision().prompt[:80])
if pr:
    pr.dump_stats("../vivi-fix/treasure.prof"); pstats.Stats(pr).sort_stats("cumulative").print_stats(30)
