"""Dualcaster Mage + Twinflame: step by step entry probe."""
from common import *
t = table({"battlefield": [(4, "Mountain"), (2, "Swamp"), "Harmonic Prodigy"], "hand": ["Twinflame", "Dualcaster Mage"]})
print("hints at main:", hint_cards(t)[:20])
hp = t.id("Harmonic Prodigy")
t.cast("Twinflame")
for i in range(6):
    d = show(t, "after cast Twinflame")
    if d is None: break
    p = pick(t, d, "Harmonic") or None
    if p: t.s.perform(decider_of(t.st, d), p)
    else: t.answer_default(d)
print("stack", stack(t), "priority", t.st.rules.priority)
print("hints w/ Twinflame on stack:", hint_cards(t))
t.cast("Dualcaster Mage")
for i in range(6):
    d = show(t, "after cast DC")
    if d is None: break
    t.answer_default(d)
print("stack", stack(t))
t.act("p1", type="pass_priority")
for i in range(8):
    d = show(t, f"pass {i}")
    if d is None:
        if t.st.rules.priority != "p1":
            t.act(t.st.rules.priority, type="pass_priority"); continue
        break
    input_ = None
    break
print("stack", stack(t), "log", t.log_tail(6))
