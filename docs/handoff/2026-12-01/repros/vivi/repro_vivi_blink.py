"""Vivi Ornitier leaves before its cast trigger resolves; and its once-each-turn mana ability after a blink.
(a) 113.7a/608.2h: Vivi's trigger "...and it deals 1 damage to each opponent" must still deal damage (last known information) when Vivi
    has left the battlefield (blinked by Displacer Kitten, bounced, killed in response). Expected: opponents lose 1; counter is lost.
(b) 400.7: a Vivi that left and returned is a new object; "activate only once each turn" doesn't see the old object's activation."""
from vcommon import *
t = vtable({"battlefield": [(4, "Island"), (4, "Mountain"), "Displacer Kitten"], "hand": ["Opt", "Opt", "Preordain"]})
vid = t.id(VIVI, "p1", "battlefield")
t.cast(t.ids("Opt", "p1", "hand")[0]); settle_to(t, lambda t: not t.zone(None, "stack"), chooser=None)
print("(setup) after Opt 1 (Kitten target none): lives", lives(t), "Vivi counters", vivi(t).counters)
t.activate(vid, "Add X"); settle_to(t, lambda t: not t.zone(None, "stack")); print("activated Vivi once: pool", poolsum(t))
# (a) cast Opt; Vivi trigger and Kitten trigger; Kitten (on top) blinks Vivi first, then Vivi's trigger resolves
def ch(t, d):
    if d.kind == "order":  # Vivi first (resolves last), Kitten on top
        v = [o.id for o in d.options if "Vivi" in (o.label or "")]; k = [o.id for o in d.options if "Kitten" in (o.label or "")]
        return {"type": "choose", "decision_id": d.id, "option_ids": v + k}
    if "Displacer Kitten" in (d.prompt or ""):
        return pick(t, d, VIVI)
    return None
before = lives(t)
t.cast(t.ids("Opt", "p1", "hand")[0]); settle_to(t, lambda t: not t.zone(None, "stack"), chooser=ch)
print("(a) lives before", before, "after", lives(t), "log:", [l for l in t.log_tail(12) if "Vivi" in l or "Damage" in l])
print("    EXPECTED each opponent -1 (113.7a LKI)")
# (b) Vivi is a new object; give it a counter with another spell (Kitten targets nothing), then activate
t.cast("Preordain"); settle_to(t, lambda t: not t.zone(None, "stack"), chooser=None)
nv = t.id(VIVI, "p1", "battlefield"); print("(b) Vivi id", vid, "->", nv, "counters", t.st.cards[nv].counters)
try:
    t.activate(nv, "Add X"); settle_to(t, lambda t: not t.zone(None, "stack")); print("    new Vivi activated: pool", poolsum(t))
except Exception as e: print("    REFUSED:", e)
print("once_per_turn", t.st.rules.once_per_turn if hasattr(t.st.rules, "once_per_turn") else None)
