"""Cling to Dust cast by escape from the graveyard offers ITSELF as its own target (601.2a: it is on the stack before targets are chosen, 601.2c).
Then: escape loop x3 with the right answers."""
from common import *
t = table({"battlefield": [(12, "Swamp")], "graveyard": ["Cling to Dust", "Dark Ritual", "Shock", "Sign in Blood", "Expedite", "Overmaster", "Cremate", "Feign Death", "Lightning Bolt", "Boltwave", "Transpose", "Big Score", "Hexing Squelcher", "Smoldering Marsh", "Grapeshot", "Treasonous Ogre", "Sol Ring"]})
cl = t.id("Cling to Dust", "p1", "graveyard")
alt = t.hints()["alt_castable"][cl][0]["id"]
print("alt id", alt)
for i in range(3):
    if i == 0:
        t.act("p1", type="cast_spell", card_id=cl)
    else:
        t.act("p1", type="cast_spell", card_id=cl)
    d = t.decision(); print(" first question:", d.kind, d.prompt[:80], "| Cling itself offered:", any(o.id == cl for o in d.options), "| zone of Cling now:", t.st.cards[cl].zone)
    if i == 0:
        # take the self-target to see what happens
        try:
            t.choose([cl]); print(" self-target ACCEPTED")
        except Exception as e: print(" self-target refused:", e)
    else:
        t.choose([[o.id for o in d.options if o.id != cl][0]])
    d = t.decision()
    if d is not None and "choose 5" in (d.prompt or ""):
        ids = [o.id for o in d.options if o.id != cl][-5:]
        t.choose(ids)
    t.resolve()
    print(f" escape {i+1}: Cling at {t.st.cards[cl].zone} gy {len(t.zone('p1','graveyard'))} exile {len(t.zone('p1','exile'))} life {t.life('p1')} hand {len(t.zone('p1','hand'))} log {t.log_tail(2)}")
print("errors", errs()[:2], "roundtrip", round(t.roundtrip(), 2))
