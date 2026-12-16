"""Omnath landfall counting: 1st/2nd/3rd resolution, 4th nothing; new object after flicker resets (400.7)."""
from lcommon import *
t = ltable({"battlefield": [(3, "Plains"), "Azusa, Lost but Seeking", "Exploration"], "hand": [(6, "Forest"), "Mountain", "Nature's Lore"]})
print("bf", bf(t), "lives", lives(t))
def step(lbl):
    a=time.perf_counter(); settle(t); print(f"{lbl}: lives {lives(t)} pool {pool(t)} ({time.perf_counter()-a:.2f}s)")
fs = t.ids("Forest", "p1", "hand")
for i in range(4):
    play_land(t, fs[i]); step(f"land {i+1}")
print("log", t.log_tail(6))
# flicker Omnath: move to hand then back (new object)
om = t.id(OM, "p1", "battlefield")
t.act("p1", type="move", card_ids=[om], to={"zone": "hand", "player": "p1"})
om2 = t.id(OM, "p1", "hand"); print("same id after move?", om2 == om)
t.act("p1", type="move", card_ids=[om2], to={"zone": "battlefield", "player": "p1"}); settle(t)
t.mana(G=2)
t.cast("Nature's Lore"); settle(t, chooser=rules(("search|choose|Forest", "Forest"))); print("NL", t.log_tail(4)); step("Nature's Lore land after Omnath re-entered (expect +4 life, new object 400.7)")
# next turn reset
t.to_main("p1")
while t.st.turn.active_player != "p1" or t.st.turn.number < 3:
    t.act(t.st.rules.priority, type="pass_priority")
    while t.decision(): t.answer_default()
t.to_main("p1"); print("turn", t.st.turn.number, t.st.turn.active_player)
l0=lives(t); play_land(t, fs[5]); step("first land of new turn (expect +4)")
print("errors", errs()[:3])
