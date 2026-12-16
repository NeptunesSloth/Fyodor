"""Mossborn Hydra doubling a big counter count hits the 400-step valve (Counter action delta <= 1000 -> >400 counter steps):
the land play itself is refused; with hold_priority the land enters but pass_priority fails forever -> soft lock.
CR 701.10e doubling counters = put that many more; 608.2 the ability just resolves."""
from lcommon import *
t = ltable({"battlefield": [(4, "Forest"), "Azusa, Lost but Seeking", "Exploration"], "hand": ["Mossborn Hydra", (4, "Plains")]}, omnath=False)
t.mana(G=3); t.cast("Mossborn Hydra"); settle(t)
hy = t.id("Mossborn Hydra", "p1", "battlefield")
t.act("p1", type="set_counter", card_id=hy, kind="+1/+1", value=100000)
pls = t.ids("Plains", "p1", "hand")
for i in range(2):
    play_land(t, pls[i]); settle(t); print(f"land {i+1}: hydra {t.st.cards[hy].counters}")
try: play_land(t, pls[2]); print("land 3 ok", t.st.cards[hy].counters)
except Exception as e: print("land 3 (auto-pass) REFUSED:", e, "| land still in hand:", pls[2] in t.zone("p1", "hand"))
t.act("p1", type="set_prefs", hold_priority=True)
play_land(t, pls[2]); print("hold_priority: land played, stack", stack(t))
for k in range(3):
    try: t.act("p1", type="pass_priority"); print("pass ok", t.st.cards[hy].counters); break
    except Exception as e: print(f"pass {k+1} REFUSED:", e, "stack", stack(t))
