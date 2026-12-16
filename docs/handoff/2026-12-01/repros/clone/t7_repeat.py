"""Repeat feature on this deck's only repeatable sequences (no infinite loop in the list):
A) Helm of the Host equip Adrix -> Biovisionary -> Adrix, repeated (mana sink; exits when mana runs out)
B) Replication Technique demonstrate (p1 + opponent copies)."""
from ccommon import *
t = ctable({"battlefield": [(12, "Island"), "Helm of the Host", "Biovisionary"]})
t.act("p1", type="set_prefs", hold_priority=False)
t.mana(U=52)
helm = t.id("Helm of the Host", "p1", "battlefield")
for tgt in ("Biovisionary", ADRIX):
    t.activate("Helm of the Host", "Equip", targets=[t.id(tgt, "p1", "battlefield")]); go(t)
print("attached to", t.st.cards[t.st.cards[helm].attached_to].name if getattr(t.st.cards[helm], "attached_to", None) else None, "pool", poolsum(t))
print("repeatable", t.view()["rules"]["repeatable"][-6:])
cnt, labels = period(t, r"Equip|Helm|activate") if False else (None, None)
ok = try_repeat(t, Rec := type("R", (), {"note": staticmethod(print), "d": {"timings": {}}})(), count=2, times=5)
print("after repeat: pool", poolsum(t), "(52-10-50=... expect 2 left after 5 more loops of 10)", "attached", t.st.cards[t.st.cards[helm].attached_to].name if t.st.cards[helm].attached_to else None)
ok = try_repeat(t, Rec, count=2, times=5)
print("repeat beyond mana: pool", poolsum(t), "decision", t.decision().kind if t.decision() else None, "stack", stack(t), "errs", errs()[:2])

import sys; sys.exit(0)
print("== Replication Technique demonstrate")
t = ctable({"battlefield": [(12, "Island"), "Biovisionary"], "hand": ["Replication Technique"]})
t.mana(U=5)
t.act("p1", type="cast_spell", card_id=t.id("Replication Technique"), targets=[t.id("Biovisionary", "p1", "battlefield")])
go(t, rules(("demonstrate|copy it|copy this", "yes|copy"), ("opponent", "Bob|p2")), verbose=True)
print("  p1", bf(t), "p2", bf(t, "p2"), "(expect p1 4 Bio* (2 spells x Adrix); p2's copy can target only a permanent p2 controls)")
