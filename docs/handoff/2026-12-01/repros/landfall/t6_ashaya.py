"""Ashaya (nontoken creatures are Forest lands) + Ancient Greenwarden (landfall triggers twice; lands from graveyard) + Tatyova:
casting a creature = landfall; Lotus Cobra sees itself enter; Greenwarden land from graveyard."""
from lcommon import *
t = ltable({"battlefield": [(6, "Plains"), "Ashaya, Soul of the Wild", "Ancient Greenwarden", "Tatyova, Benthic Druid"], "hand": ["Lotus Cobra", "Meloku the Clouded Mirror"], "graveyard": ["Mountain"], "library": [(10, "Island")]})
from app.rules.layers import derive
from app.rules import characteristics as chars
def types(n):
    c = t.st.cards[t.id(n, "p1", "battlefield")]; ch = derive(t.st, c, chars.of(c, cards), cards); return ch.types, ch.subtypes
print("Omnath types", types(OM), "Tatyova", types("Tatyova, Benthic Druid"))
order_sizes = []
def ch(t, d):
    if d.kind == "order": order_sizes.append(sorted(o.label.split(" —")[0] for o in d.options))
    return None
t.mana(G=2); h0 = len(t.names("p1", "hand"))
t.cast("Lotus Cobra"); settle(t, chooser=ch)
print("Cobra entered: triggers", order_sizes[-1:] , "lives", lives(t), "pool", poolsum(t), "cobra types", types("Lotus Cobra"))
order_sizes.clear()
play_land(t, t.id("Mountain", "p1", "graveyard")); settle(t, chooser=ch)
print("Mountain from graveyard: triggers", order_sizes[-1:], "lives", lives(t), "pool", poolsum(t))
# Meloku: return a land (a nontoken creature is a land) -> illusion; recast creature -> landfall again
t.mana(G=6); t.cast("Meloku the Clouded Mirror"); settle(t, chooser=ch)
print("Meloku entered: lives", lives(t))
try:
    t.mana(C=1); t.activate("Meloku the Clouded Mirror", r"return", ); settle(t, chooser=rules(("return|choose", "Lotus Cobra")))
    print("Meloku activation: illusions", tokens(t, "Illusion"), "cobra zone", t.st.cards[t.ids("Lotus Cobra")[0]].zone, t.log_tail(3))
except Exception as e: print("Meloku err", e)
print("errors", errs()[:3])
