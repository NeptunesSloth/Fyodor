"""Repeat diverges from hand play: Reiterate (buyback) + Seething Song + Birgi + Ruby Medallion.
By hand each iteration is cast Reiterate (buyback) + pass + pass, and nets +1 R. Repeat of those 3 intents leaves the Seething Song copies on the stack."""
from common import *
t = table({"battlefield": [(9, "Mountain"), (2, "Swamp"), "Ruby Medallion", "Birgi, God of Storytelling"], "hand": ["Seething Song", "Reiterate"]}, players=4)
t.act("p1", type="set_prefs", hold_priority=True)
t.cast("Seething Song")
while stack(t) != ["Seething Song"]:
    t.act("p1", type="pass_priority")
ss = t.zone(None, "stack")[0]
if "nohold" in sys.argv: t.act("p1", type="set_prefs", hold_priority=False)
def st(): return [t.st.cards[c].name + ("*" if c != ss and t.st.cards[c].name == "Seething Song" else "") for c in t.zone(None, "stack")]
for it in range(3):
    t.act("p1", type="cast_spell", card_id=t.id("Reiterate", "p1", "hand"), buyback=True, targets=[ss])
    print(f"hand it{it}: after cast  stack {st()} prio {t.st.rules.priority} pool {poolsum(t)}")
    k = 0
    while t.zone(None, "stack") != [ss]:
        t.act("p1", type="pass_priority"); k += 1
        print(f"            after pass{k} stack {st()} prio {t.st.rules.priority} pool {poolsum(t)}")
print("recent", [p["type"] for p in t.st.rules.recent["p1"][-3:]])
try:
    K = len([p for p in t.st.rules.recent["p1"][-6:] if True]) if False else int(next((a[2:] for a in sys.argv if a.startswith("k=")), "3"))
    print("recent", [p["type"] for p in t.st.rules.recent["p1"][-K:]])
    t.act("p1", type="repeat_sequence", count=K, times=5)
except Exception as e:
    print("repeat error", e)
print("after repeat x5: stack", st(), "pool", poolsum(t), "log", t.log_tail(1))
