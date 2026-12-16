"""Mystic Reflection (Craterhoof chosen), then a creature enters: it should enter as a copy of Craterhoof (614.1c / 707.9 'enters as a copy').
Case A: token copies of Adrix (Quasiduplicate). Case B: a cast Biovisionary."""
from ccommon import *
for case in ("tokens", "cast"):
    t = ctable({"battlefield": [(12, "Island"), "Craterhoof Behemoth"], "hand": ["Mystic Reflection", "Quasiduplicate", "Biovisionary"]})
    t.mana(U=8, G=1)
    t.act("p1", type="cast_spell", card_id=t.id("Mystic Reflection"), targets=[t.id("Craterhoof Behemoth", "p1", "battlefield")])
    go(t)
    print(case, "log after reflection:", t.log_tail(2))
    if case == "tokens":
        t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id("Craterhoof Behemoth", "p1", "battlefield") if False else t.id(ADRIX, "p1", "battlefield")])
    else:
        t.cast("Biovisionary")
    seen = []
    go(t, lambda tt, d: (seen.append(d.prompt[:90]), None)[1])
    print("  prompts", seen)
    print("  bf", bf(t), "  expected: the entering creature(s) are Craterhoof Behemoth copies")
    print("  log", t.log_tail(4))
