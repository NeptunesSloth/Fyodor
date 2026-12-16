"""Electro + Ruby Medallion + Reiterate/Seething Song (+1 R per loop, red mana kept between steps) -> combat -> postcombat Twinflame+Dualcaster paid from the kept pool."""
from common import *
t = table({"battlefield": [(9, "Mountain"), (2, "Swamp"), "Ruby Medallion", "Electro, Assaulting Battery", "Hexing Squelcher"], "hand": ["Seething Song", "Reiterate", "Twinflame", "Dualcaster Mage"]}, players=4)
t.act("p1", type="set_prefs", auto_target=True)
t.act("p1", type="set_prefs", hold_priority=True)
t.cast("Seething Song")
while stack(t) != ["Seething Song"]:
    if t.decision(): t.answer_default(); continue
    t.act("p1", type="pass_priority")
t.act("p1", type="set_prefs", hold_priority=False)
ss = t.zone(None, "stack")[0]
t.act("p1", type="cast_spell", card_id=t.id("Reiterate", "p1", "hand"), buyback=True, targets=[ss])
while t.zone(None, "stack") != [ss]:
    if t.decision(): t.answer_default(); continue
    t.act("p1", type="pass_priority")
rec = t.st.rules.recent["p1"]; k = next(i for i in range(1, len(rec)+1) if rec[-i]["type"] == "cast_spell")
a = time.perf_counter(); t.act("p1", type="repeat_sequence", count=k, times=30)
print(f"repeat x30 {time.perf_counter()-a:.2f}s", t.log_tail(1), "pool", pool(t))
t.resolve()
print("pool after SS resolves", pool(t), "lands untapped", sum(1 for c in t.zone('p1','battlefield') if not t.st.cards[c].tapped and t.st.cards[c].name in ('Mountain','Swamp')))
# go to combat, attack with nothing, reach postcombat main
t.act("p1", type="pass_priority")
for _ in range(30):
    d = t.decision()
    if d is not None and d.kind == "declare_attackers":
        t.act("p1", type="declare_attackers", attackers=[]); continue
    if t.st.turn.phase == "main2" and t.st.rules.priority == "p1": break
    if d is not None: t.answer_default(d); continue
    t.act(t.st.rules.priority, type="pass_priority")
print("phase", t.st.turn.phase, "pool kept", pool(t))
t.act("p1", type="set_prefs", hold_priority=True)
t.cast("Twinflame"); d = t.decision(); t.s.perform("p1", pick(t, d, "Hexing"))
t.cast("Dualcaster Mage"); t.act("p1", type="set_prefs", hold_priority=False)
n = [0]
def ch(t, d):
    if "keep its target" in (d.prompt or ""):
        n[0] += 1
        if n[0] > 5: return {"type": "choose", "decision_id": d.id, "option_ids": ["keep"]}
        o = [o for o in d.options if o.card_id in t.st.cards and t.st.cards[o.card_id].name == "Dualcaster Mage"]
        return {"type": "choose", "decision_id": d.id, "option_ids": [o[-1].id]}
t.resolve(ch)
print("DC", len(t.ids("Dualcaster Mage", "p1", "battlefield")), "pool", pool(t), "errors", errs()[:2])
print("roundtrip", round(t.roundtrip(), 2))
