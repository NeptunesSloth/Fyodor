"""Hint 'summoning_sick' lists hasty Twinflame / Molten Duplication tokens (view.py: chars.of instead of derived characteristics)."""
from common import *
from app.rules.layers import derive
from app.rules import characteristics as chars
t = table({"battlefield": [(6, "Mountain"), "Storm-Kiln Artist", "Llanowar Elves"], "hand": ["Molten Duplication", "Twinflame"]}, players=2)
t.act("p1", type="set_prefs", auto_target=True)
t.cast("Molten Duplication"); d = t.decision()
if d: t.s.perform("p1", pick(t, d, "Storm-Kiln"))
t.resolve()
t.cast("Twinflame"); d = t.decision()
if d: t.s.perform("p1", pick(t, d, "Llanowar"))
t.resolve()
for c in t.zone("p1", "battlefield"):
    card = t.st.cards[c]
    if card.is_token and card.name in ("Storm-Kiln Artist", "Llanowar Elves"):
        ch = derive(t.st, card, chars.of(card, cards), cards)
        print(card.name, "types", ch.types if hasattr(ch, "types") else ch.type_line, "P/T", ch.power, ch.toughness, "keywords", getattr(ch, "keywords", None))
sick = [t.st.cards[c].name for c in t.hints().get("summoning_sick", [])]
print("summoning_sick hint:", sick)
print("activatable hint:", [t.st.cards[x["card_id"]].name if isinstance(x, dict) and x.get("card_id") in t.st.cards else x for x in (t.hints().get("activatable") or [])][:10])
tok = [c for c in t.ids("Llanowar Elves", "p1", "battlefield") if t.st.cards[c].is_token][0]
try:
    t.activate(tok, r"Add"); print("hasty Elves token tapped for mana OK, pool", pool(t))
except Exception as e: print("activate failed", e)
arts = [t.st.cards[c].name for c in t.zone("p1", "battlefield") if "Artifact" in derive(t.st, t.st.cards[c], chars.of(t.st.cards[c], cards), cards).types]
print("artifacts", arts)
for c in t.ids("Storm-Kiln Artist", "p1", "battlefield"):
    ch = derive(t.st, t.st.cards[c], chars.of(t.st.cards[c], cards), cards); print("SKA", t.st.cards[c].is_token, ch.power, ch.toughness, "pt", ch.pt)
print(t.view()["cards"][t.ids("Storm-Kiln Artist", "p1", "battlefield")[0]].get("power") if isinstance(t.view().get("cards"), dict) else "")
