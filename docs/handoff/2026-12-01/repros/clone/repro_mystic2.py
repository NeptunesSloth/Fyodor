"""Mystic Reflection + token creation: copy tokens (Quasiduplicate on Biovisionary) and a plain token (Pongify -> Ape for p1)."""
from ccommon import *
for case in ("quasi_bio", "quasi_bio_noadrix", "pongify_ape"):
    t = ctable({"battlefield": [(12, "Island"), "Craterhoof Behemoth", "Biovisionary"], "hand": ["Mystic Reflection", "Quasiduplicate", "Pongify"]}, adrix=(case != "quasi_bio_noadrix"))
    t.mana(U=8, G=1)
    t.act("p1", type="cast_spell", card_id=t.id("Mystic Reflection"), targets=[t.id("Craterhoof Behemoth", "p1", "battlefield")]); go(t)
    if case.startswith("quasi"):
        t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id("Biovisionary", "p1", "battlefield")])
    else:
        t.act("p1", type="cast_spell", card_id=t.id("Pongify"), targets=[t.id("Biovisionary", "p1", "battlefield")])
    go(t)
    print(case, bf(t), "| expected new tokens are Craterhoof Behemoth copies")
