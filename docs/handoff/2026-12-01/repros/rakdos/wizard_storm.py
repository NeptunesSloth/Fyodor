"""Ruby Medallion + Reiterate(buyback) + Seething Song (mana-neutral) with a Vivi's Persistence Wizard token pinging per cast, then Grapeshot.
usage: wizard_storm.py REPEAT_TIMES [birgi] [trance]"""
from common import *
R = int(sys.argv[1]); FL = sys.argv[2:]
bf = [(10, "Mountain"), (2, "Swamp"), "Ruby Medallion"] + (["Birgi, God of Storytelling"] if "birgi" in FL else [])
t = table({"battlefield": bf, "hand": ["Vivi's Persistence", "Seething Song", "Reiterate", "Grapeshot"]}, players=4)
if "noauto" not in FL: t.act("p1", type="set_prefs", auto_target=True)
t.cast("Vivi's Persistence"); t.resolve()
print("wizard tokens", tokens(t), "lives", lives(t))
print("cost_now hint:", {t.st.cards[k].name: v for k, v in (t.hints().get("cost_now") or {}).items()}, "optional_costs", t.hints().get("optional_costs"))
t.act("p1", type="set_prefs", hold_priority=True)
t.cast("Seething Song")
while stack(t) != ["Seething Song"]:
    if t.decision(): show(t, "ss"); t.answer_default(); continue
    t.act("p1", type="pass_priority")
t.act("p1", type="set_prefs", hold_priority=False)
ss = t.zone(None, "stack")[0]
print("before loop pool", poolsum(t), "lives", lives(t))
def once(i):
    t.act("p1", type="cast_spell", card_id=t.id("Reiterate", "p1", "hand"), buyback=True, targets=[ss])
    g = 0
    while t.zone(None, "stack") != [ss] and g < 30:
        g += 1
        if t.decision(): show(t, f"it{i}"); t.answer_default(); continue
        t.act("p1", type="pass_priority")
per = timed(once, 5)
print("by hand x5 per-iter", [round(x, 3) for x in per], "pool", poolsum(t), "lives", lives(t))
rec = t.st.rules.recent["p1"]; k = next(i for i in range(1, len(rec)+1) if rec[-i]["type"] == "cast_spell")
print("sequence", [p["type"] for p in rec[-k:]])
a = time.perf_counter()
try:
    t.act("p1", type="repeat_sequence", count=k, times=R)
except Exception as e: print("repeat refused", e)
print(f"repeat x{R}: {time.perf_counter()-a:.2f}s log", t.log_tail(1), "pool", poolsum(t), "lives", lives(t), "lost", list(t.st.rules.lost), "winner", t.st.rules.winner)
if t.st.rules.winner is None:
    t.resolve()
    from app.rules import history as H
    print("pool after SS", poolsum(t))
    a = time.perf_counter(); ncopy = [0]
    t.cast("Grapeshot", targets=["p2"])
    def chg(t, d):
        ncopy[0] += 1
        if ncopy[0] <= 3: show(t, "grapeshot")
        if "new target" in (d.prompt or "") or "keep" in [o.id for o in d.options]:
            o = [o.id for o in d.options if o.id in ("p3",)]
            if o: return {"type": "choose", "decision_id": d.id, "option_ids": o}
        return None
    t.resolve(chg)
    print(f"Grapeshot {time.perf_counter()-a:.2f}s prompts {ncopy[0]} lives", lives(t), "lost", list(t.st.rules.lost), "winner", t.st.rules.winner, "log", t.log_tail(3))
print("errors", errs()[:3])
print("roundtrip", round(t.roundtrip(), 2))
