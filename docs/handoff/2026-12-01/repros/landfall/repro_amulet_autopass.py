"""Default prefs (+hold_priority): Amulet of Vigor + Selesnya Sanctuary. After ordering the triggers (bounce first = resolves last),
the engine auto-passes through Amulet's untap and Omnath straight into the bounce choice: the player never gets priority with the
untapped Sanctuary, so the standard 'tap it in response to its own bounce trigger' play is impossible unless full_control is on.
CR 117.3b/117.3c: a player receives priority after each resolution; 605.3a mana abilities need priority."""
from lcommon import *
t = ltable({"battlefield": [(3, "Plains"), "Amulet of Vigor"], "hand": ["Selesnya Sanctuary"]})
t.act("p1", type="set_prefs", hold_priority=True)
ss = play_land(t, "Selesnya Sanctuary")
d = t.decision(); lab = {o.id: o.label for o in d.options}
ids = sorted(lab, key=lambda i: 0 if "Sanctuary" in lab[i] else (1 if "Omnath" in lab[i] else 2))
t.choose(ids)
d = t.decision()
print("after ordering: stack", stack(t), "| priority", t.st.rules.priority, "| open decision:", d and d.prompt, "| Sanctuary tapped:", t.st.cards[ss].tapped)
try: t.activate(ss, r"Add"); print("tapped Sanctuary in response: OK")
except Exception as e: print("cannot tap Sanctuary in response:", e)
