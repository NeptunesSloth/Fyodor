"""Repeat on the Dualcaster loops (finding 6). usage: repeat_dc.py SPELL N"""
from common import *
SPELL = sys.argv[1]; N = int(sys.argv[2])
t = table({"battlefield": [(7, "Mountain"), (3, "Swamp"), "Hexing Squelcher"], "hand": [SPELL, "Dualcaster Mage"]})
t.act("p1", type="set_prefs", hold_priority=True)
t.cast(SPELL); d = t.decision(); t.s.perform("p1", pick(t, d, "Hexing"))
t.cast("Dualcaster Mage"); t.act("p1", type="set_prefs", hold_priority=False)
def dcs(): return [c.id for c in t.st.cards.values() if c.name == "Dualcaster Mage" and c.zone == "p1:battlefield"]
answers = 0
def step():
    global answers
    for _ in range(30):
        d = t.decision()
        if d is None:
            t.act("p1", type="pass_priority"); continue
        pr = d.prompt or ""
        if "keep its target" in pr:
            o = [o for o in d.options if o.card_id in t.st.cards and t.st.cards[o.card_id].name == "Dualcaster Mage"]
            t.choose([o[-1].id]); answers += 1; return
        t.answer_default(d); answers += 1
for _ in range(3): step()
while t.decision() is None: t.act("p1", type="pass_priority")
rec = t.st.rules.recent["p1"]; labels = t.view()["rules"]["repeatable"]
print("labels", labels[-8:])
# loop = from the newest answer equal to the first answer of the last block: find period by matching labels
n = len(labels)
k = next(L for L in range(1, n // 2 + 1) if labels[n-L:] == labels[n-2*L:n-L])
print("period", k, "dualcasters", len(dcs()), "hand answers", answers)
a = time.perf_counter()
try:
    t.act("p1", type="repeat_sequence", count=k, times=N)
except Exception as e: print("repeat refused:", e)
print(f"after repeat {time.perf_counter()-a:.2f}s: dualcasters", len(dcs()), "log", t.log_tail(1), "decision", t.decision() and t.decision().prompt[:80])
print("errors", errs()[:3]); print("roundtrip", round(t.roundtrip(), 2))
