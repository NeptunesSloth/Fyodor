"""Saw in Half + Dualcaster Mage (respond to own Saw in Half). usage: saw_loop.py N [extra,board]"""
from common import *
from app.rules.layers import derive
from app.rules import characteristics as chars
N = int(sys.argv[1]); EXTRA = [x for x in sys.argv[2].split(",") if x] if len(sys.argv) > 2 else []
t = table({"battlefield": [(7, "Mountain"), (3, "Swamp"), "Hexing Squelcher"] + EXTRA, "hand": ["Saw in Half", "Dualcaster Mage", "Grapeshot"]})
t.act("p1", type="set_prefs", auto_target=True)
t.act("p1", type="set_prefs", hold_priority=True)
t.cast("Saw in Half")
d = t.decision(); show(t, "saw target"); t.s.perform("p1", pick(t, d, "Hexing"))
print("stack", stack(t), "castable", [t.st.cards[c].name for c in t.hints().get("castable", [])])
t.cast("Dualcaster Mage")
t.act("p1", type="set_prefs", hold_priority=False)
def dcs(): return [c.id for c in t.st.cards.values() if c.name == "Dualcaster Mage" and c.zone == "p1:battlefield"]
STOP = [False]; asked = {"copy": 0, "other": []}
def ch(t, d):
    pr = d.prompt or ""
    if re.search(r"keep its target or choose a new", pr):
        asked["copy"] += 1
        if asked["copy"] <= 2: show(t, "copy")
        if STOP[0]:
            return {"type": "choose", "decision_id": d.id, "option_ids": ["keep"]}
        # target a Dualcaster other than the trigger's source, prefer oldest token (not the one whose trigger this is)
        opts = [o for o in d.options if o.card_id in t.st.cards and t.st.cards[o.card_id].name == "Dualcaster Mage"]
        return {"type": "choose", "decision_id": d.id, "option_ids": [opts[0].id]} if opts else {"type": "choose", "decision_id": d.id, "option_ids": ["keep"]}
    asked["other"].append(pr[:80]); show(t, "other")
    return None
a0 = time.perf_counter()
t.resolve(ch, stop=lambda t: (STOP.__setitem__(0, len(dcs()) >= N) or False))
print(f"loop: {len(dcs())} Dualcasters on bf in {time.perf_counter()-a0:.2f}s; asked {asked['copy']} other {asked['other'][:3]}")
pts = {}
for c in dcs():
    card = t.st.cards[c]; ch_ = derive(t.st, card, chars.of(card, cards), cards)
    pts[(ch_.power, ch_.toughness, card.is_token)] = pts.get((ch_.power, ch_.toughness, card.is_token), 0) + 1
print("DC P/T/token:", pts, "graveyard", t.names("p1", "graveyard"), "stack", stack(t))
print("Squelchers", len(t.ids("Hexing Squelcher", "p1", "battlefield")), "treasures", tokens(t, "Treasure"), "log", t.log_tail(4))
print("errors", errs()[:3])
print("roundtrip", round(t.roundtrip(), 2))
