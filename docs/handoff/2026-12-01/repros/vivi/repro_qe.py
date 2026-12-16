"""Quicksilver Elemental / Marvin, Murderous Mimic using Vivi Ornitier's {0} mana ability (X = this creature's power)."""
from vcommon import *
t = vtable({"battlefield": [(3, "Island"), (3, "Mountain"), "Quicksilver Elemental", "Marvin, Murderous Mimic"], "hand": ["Opt"]})
q = t.id("Quicksilver Elemental", "p1", "battlefield"); v = t.id(VIVI, "p1", "battlefield")
t.act("p1", type="activate_ability", card_id=q, ability=0, targets=[v])
settle_to(t, lambda t: not t.zone(None, "stack"), verbose=True)
print("log", t.log_tail(5)); print("QE abilities", t.abilities(q))
for who in (q, t.id("Marvin, Murderous Mimic", "p1", "battlefield")):
    try:
        t.activate(who, "Add X"); settle_to(t, lambda t: not t.zone(None, "stack"), verbose=True); print(t.st.cards[who].name, "mana ok: pool", poolsum(t))
    except Exception as e: print(t.st.cards[who].name, "REFUSED:", str(e)[:250])
h = t.hints(); print("activatable hint for QE:", [x for x in (h.get("activatable") or []) if (x.get("card_id") if isinstance(x, dict) else x) == q] if isinstance(h.get("activatable"), list) else {k: v for k, v in (h.get("activatable") or {}).items() if k == q})
from app.rules.layers import derive
from app.rules import characteristics as chars
c = t.st.cards[q]; ch = derive(t.st, c, chars.of(c, cards), cards); print("derived QE abilities", [(a.index, a.kind, a.text[:60]) for a in ch.abilities])
print("QE grants", json.dumps({k: v for k, v in [e for e in t.st.rules.model_dump(mode="json").get("effects", []) if q in json.dumps(e)][0].items() if v not in (None, [], {}, False, "")}))
