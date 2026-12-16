"""Esix + Adrix, Adrix applied first, Craterhoof chosen (616.1); Helm tokens are the hasty attack options."""
from ccommon import *
for order in ("Apply Adrix", "Apply Esix"):
    t = ctable({"battlefield": [(12, "Island"), "Esix, Fractal Bloom", "Craterhoof Behemoth", "Biovisionary"], "hand": ["Quasiduplicate"]})
    t.mana(U=3)
    t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id("Biovisionary", "p1", "battlefield")])
    def chooser(tt, d):
        if "token replacement" in d.prompt:
            return pick(tt, d, order) or pick(tt, d, "Apply")
        if "replacement token copies" in d.prompt:
            return pick(tt, d, "Craterhoof")
        return None
    go(t, chooser)
    print(order, "first:", bf(t), "(expect 2 Craterhoof* either order)")
t = ctable({"battlefield": [(12, "Island"), "Helm of the Host"]})
t.mana(U=5)
t.activate("Helm of the Host", "Equip", targets=[t.id(ADRIX, "p1", "battlefield")]); go(t)
for _ in range(10):
    if t.decision() is not None or t.st.turn.phase != "main1": break
    t.act(t.st.rules.priority, type="pass_priority")
go(t, lambda tt, d: None if d.kind != "declare_attackers" else None, limit=1) if False else None
while t.decision() is None: t.act(t.st.rules.priority, type="pass_priority")
d = t.decision()
toks = [c for c in t.zone("p1", "battlefield") if t.st.cards[c].is_token]
print("attack options", [o.id[2:] for o in d.options if o.id.startswith("a:")], "tokens", toks, "nontoken adrix", t.id(ADRIX, "p1", "battlefield") if False else [c for c in t.zone("p1", "battlefield") if ch(t, c).name == ADRIX and not t.st.cards[c].is_token])
