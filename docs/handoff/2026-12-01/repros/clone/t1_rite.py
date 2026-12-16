"""Adrix + kicked Rite of Replication on Biovisionary: 5 -> 10 tokens (Adrix 614.1a), Biovisionary wins at end step (4+ named)."""
from ccommon import *
import traceback
def sec(name, fn):
    print("==", name)
    a=time.perf_counter()
    try: fn()
    except Exception: traceback.print_exc()
    print("   errs", errs()[:3], f"{time.perf_counter()-a:.2f}s")

def rite():
    t = ctable({"battlefield": [(12, "Island"), "Biovisionary"], "hand": ["Rite of Replication"]})
    t.mana(U=12)
    t.cast("Rite of Replication", kicked=None) if False else t.act("p1", type="cast_spell", card_id=t.id("Rite of Replication"), kicker=1, targets=[t.id("Biovisionary","p1","battlefield")])
    go(t, verbose=True)
    print("  bf", bf(t))
    bio = [c for c in t.zone("p1","battlefield") if t.st.cards[c].name=="Biovisionary" and t.st.cards[c].is_token]
    print("  tok", desc(t, bio[0]) if bio else None)
    # to end step
    for _ in range(40):
        if t.st.rules.winner or t.st.turn.phase in ("end",) and not t.zone(None,"stack"): break
        if t.decision(): t.answer_default(); continue
        t.act(t.st.rules.priority, type="pass_priority")
    go(t)
    print("  winner", t.st.rules.winner, t.st.turn.phase, t.log_tail(3))
sec("rite kicked + adrix -> biovisionary", rite)

def vigor():
    t = ctable({"battlefield": [(12, "Island"), "Biovisionary", "Primal Vigor"], "hand": ["Quasiduplicate"]})
    t.mana(U=3)
    t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id("Biovisionary","p1","battlefield")])
    go(t, verbose=True)
    print("  bf (expect 4 Biovisionary* : 2 doublers 1->4)", bf(t))
sec("adrix + primal vigor", vigor)

def spark():
    t = ctable({"battlefield": [(12, "Island"), "Biovisionary"], "hand": ["Spark Double", "Quasiduplicate"]})
    t.mana(U=8)
    t.cast("Spark Double")
    go(t, rules(("copy|enter as", "Adrix")), verbose=True)
    sd = [c for c in t.zone("p1","battlefield") if ch(t,c).name==ADRIX]
    for c in sd: print("  ", desc(t,c))
    t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id("Biovisionary","p1","battlefield")])
    go(t, verbose=True)
    print("  bf (expect 2 Adrix (no legend rule since copy nonlegendary), 4 Biovisionary*)", bf(t))
sec("spark double as adrix", spark)
