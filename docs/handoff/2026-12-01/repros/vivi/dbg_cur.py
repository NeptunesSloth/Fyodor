from vcommon import *
t = vtable({"battlefield": [(6, "Island"), (6, "Mountain"), "Niv-Mizzet, Parun"], "hand": ["Opt", "Curiosity"]})
t.cast("Curiosity")
settle_to(t, lambda t: False, chooser=rules((r"enchant|target", "Niv-Mizzet, Parun")), verbose=True)
print(lives(t)); print("\n".join(t.log_tail(14)))
