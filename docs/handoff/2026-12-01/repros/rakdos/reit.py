"""Reiterate (buyback) loop on a mana spell. usage: reit.py TARGETSPELL "board,cards" N [flags: hold, repeatN, grapeshot]"""
from common import *
TGT = sys.argv[1]; EXTRA = [x for x in sys.argv[2].split(";") if x]; N = int(sys.argv[3]); FLAGS = sys.argv[4:]
hand = [TGT, "Reiterate", "Grapeshot"] + (["Bonus Round"] if "bonus" in FLAGS else [])
t = table({"battlefield": [(9, "Mountain"), (2, "Swamp")] + EXTRA + [(3, "Mountain")][:1 if TGT == "Mana Geyser" else 0], "hand": hand}, players=4)
if "opptapped" in FLAGS:  # opponents each have 4 tapped lands (cast things on our turn)
    for pid, land in (("p2", "Forest"), ("p3", "Mountain"), ("p4", "Plains")):
        ids = t.ids(land, pid, "library")[:4]
        t.act("p1", type="move", card_ids=ids, to={"zone": "battlefield", "player": pid})
        while t.decision() is not None: t.answer_default()
        try:
            t.act(pid, type="tap", card_ids=ids, tapped=True)
        except Exception as e:
            print("tap refused", e)
        while t.decision() is not None: t.answer_default()
    print("opp tapped lands", sum(1 for c in t.st.cards.values() if c.owner != "p1" and c.zone.endswith("battlefield") and c.tapped))
# Bonus Round first, if asked
if "bonus" in FLAGS:
    pass
t.act("p1", type="set_prefs", hold_priority=True)
t.act("p1", type="set_prefs", auto_target=True)
if "bonus" in FLAGS:
    t.mana("p1", R=3); t.cast("Bonus Round"); t.resolve()
for x in FLAGS:
    if x.startswith("level2"):  # Artist's Talent to level 2
        pass
p_start = poolsum(t)
t.cast(TGT)
print("after casting", TGT, "stack", stack(t), "pool", pool(t), "decision", t.decision() and t.decision().prompt)
while t.decision() is not None: show(t, "tgt"); t.answer_default()
# resolve triggers above the target spell (Birgi/Electro/Storm-Kiln) but not the spell itself
def settle_above():
    g = 0
    while g < 50:
        g += 1
        d = t.decision()
        if d is not None:
            show(t, "settle"); t.answer_default(d); continue
        st = stack(t)
        if not st or st == [TGT] or (st and st[-1] == TGT and "bonus" not in FLAGS):
            return
        if "bonus" in FLAGS and st.count(TGT) <= 1 and st[-1] == TGT: return
        t.act("p1", type="pass_priority")
settle_above()
if "nohold" in FLAGS: t.act("p1", type="set_prefs", hold_priority=False)
print("before loop: stack", stack(t), "pool", pool(t), "castable", [t.st.cards[c].name for c in t.hints().get("castable", [])], "cost_now", {t.st.cards[k].name: v for k, v in (t.hints().get("cost_now") or {}).items()})
lands_untapped = lambda: sum(1 for c in t.zone("p1", "battlefield") if not t.st.cards[c].tapped and t.st.cards[c].name in ("Mountain", "Swamp"))
tgt_id = [c for c in t.zone(None, "stack") if t.st.cards[c].name == TGT][0]
hist = []
base_len = len(t.zone(None, "stack"))
def once(i):
    rid = t.id("Reiterate", "p1", "hand")
    before = poolsum(t)
    t.act("p1", type="cast_spell", card_id=rid, buyback=True, targets=[tgt_id])
    g = 0
    while g < 60:
        g += 1
        d = t.decision()
        if d is not None:
            if i == 0: show(t, "loop")
            t.answer_default(d); continue
        if t.zone(None, "stack") == [tgt_id] or (t.zone(None, "stack") and t.zone(None, "stack")[-1] == tgt_id and not t.ids("Reiterate", "p1", "stack") and i >= 0 and "bonus" in FLAGS and len(t.zone(None, "stack")) == base_len): break
        if not t.zone(None, "stack"): break
        t.act("p1", type="pass_priority")
    hist.append((before, poolsum(t), lands_untapped()))
try:
    timed(once, N)
except Exception as e:
    print("loop stopped:", type(e).__name__, str(e)[:300])
print("iterations", len(hist), "pool before/after/untapped lands per iter:", hist[:6], "...", hist[-3:])
print("stack", stack(t), "Reiterate in", [t.st.cards[c].zone for c in t.ids("Reiterate", "p1")], "pool", pool(t), "storm-ish spells cast", t.log_tail(3))
rec = t.st.rules.recent.get("p1", [])
print("recent:", [(p["type"], p.get("buyback")) for p in rec[-6:]])
class R:
    d = {"timings": {}}
    def note(self, *x): print("   ", *x)
rec = t.st.rules.recent.get("p1", [])
kauto = next(i for i in range(1, len(rec)+1) if rec[-i]["type"] == "cast_spell")
print("auto k", kauto, [p["type"] for p in rec[-kauto:]], [ (p.get("option_ids")) for p in rec[-kauto:]])
KS = [int(f[2:]) for f in FLAGS if f.startswith("k=")] or [kauto]
for k in KS:
    if try_repeat(t, R(), k, int(next((f[6:] for f in FLAGS if f.startswith("repeat")), "100")), label=f"repeat k={k}"):
        print("   pool after repeat", poolsum(t), "stack", stack(t), "Reiterate zone", [t.st.cards[c].zone for c in t.ids("Reiterate", "p1")], "log", t.log_tail(4)); break
print("errors", errs()[:3])
if "grapeshot" in FLAGS:
    # let the target spell resolve, then cast Grapeshot with storm
    t.act("p1", type="set_prefs", hold_priority=False)
    t.resolve()
    print("pool", poolsum(t), "lives", lives(t))
    a = time.perf_counter()
    t.cast("Grapeshot", targets=["p2"])
    t.resolve(rules((r"target|damage|copy|new", "p3")))
    print(f"Grapeshot {time.perf_counter()-a:.2f}s lives", lives(t), "log", t.log_tail(3))
print("roundtrip", round(t.roundtrip(), 2))
