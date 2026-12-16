"""Yawgmoth's Will: 'If a card would be put into your graveyard from anywhere this turn, exile that card instead.' (614.1a replacement)
Check: Lotus Petal sacrificed for mana, Big Score discard, Shock'd own creature dying, Treasure-like sac."""
from common import *
t = table({"battlefield": [(6, "Swamp"), (2, "Mountain"), "Lotus Petal", "Hexing Squelcher"], "hand": ["Yawgmoth's Will", "Shock", "Big Score", "Dark Ritual", "Sign in Blood"]})
t.cast("Yawgmoth's Will"); t.resolve()
t.activate("Lotus Petal", r"Add")
while t.decision(): t.answer_default()
print("after Petal sac: gy", t.names("p1", "graveyard"), "exile", t.names("p1", "exile"))
t.cast("Shock", targets=[t.id("Hexing Squelcher", "p1", "battlefield")]); t.resolve()
print("after Shock kills own Squelcher: gy", t.names("p1", "graveyard"), "exile", t.names("p1", "exile"))
t.cast("Big Score"); t.resolve(rules((r"discard", "Dark Ritual")))
print("after Big Score discard: gy", t.names("p1", "graveyard"), "exile", t.names("p1", "exile"))
print("log", t.log_tail(6))
