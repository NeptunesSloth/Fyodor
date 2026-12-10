"""Esix + Adrix replacement ordering (616.1), Helm on Adrix, Sakashima as Adrix, Double Major on commander spell."""
from ccommon import *
import traceback
def sec(name, fn):
    print("==", name); a=time.perf_counter()
    try: fn()
    except Exception: traceback.print_exc()
    print("   errs", errs()[:3], f"{time.perf_counter()-a:.2f}s")

def esix(order):
    def f():
        t = ctable({"battlefield": [(12, "Island"), "Esix, Fractal Bloom", "Craterhoof Behemoth", "Biovisionary"], "hand": ["Quasiduplicate"]})
        t.mana(U=3)
        t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id("Biovisionary","p1","battlefield")])
        seen=[]
        def chooser(tt, d):
            seen.append(d.prompt[:150])
            if re.search("order|which.*first|apply first|replacement", d.prompt, re.I):
                return pick(tt, d, order)
            if re.search("Esix|instead|copies of", d.prompt, re.I):
                p = pick(tt, d, "Craterhoof")
                if p: return p
                return pick(tt, d, "yes|use|apply")
            return None
        go(t, chooser, verbose=True)
        print("  prompts", seen)
        print("  bf", bf(t))
    return f
sec("esix+adrix order Adrix first (expect 2 Craterhoof* either order: Esix 1 Bio->1 Hoof, Adrix x2)", esix("Adrix"))
sec("esix+adrix order Esix first", esix("Esix"))

def helm():
    t = ctable({"battlefield": [(12, "Island"), "Helm of the Host"]})
    t.mana(U=5)
    t.activate("Helm of the Host", "Equip", targets=[t.id(ADRIX,"p1","battlefield")])
    go(t, verbose=True)
    # move to beginning of combat
    for _ in range(10):
        if t.st.turn.phase not in ("main1",): break
        t.act(t.st.rules.priority, type="pass_priority")
    print("  phase", t.st.turn.phase, t.st.turn.step if hasattr(t.st.turn,'step') else '')
    go(t, verbose=True)
    for c in t.zone("p1","battlefield"):
        if ch(t,c).name==ADRIX: print("  ", desc(t,c), "haste?", 'Haste' in str(ch(t,c).keywords) if hasattr(ch(t,c),'keywords') else '?')
    print("  bf (expect Adrix + 2 nonlegendary Adrix* tokens w/ haste)", bf(t))
    print("  roundtrip", t.roundtrip())
sec("helm of the host on adrix", helm)

def saka():
    t = ctable({"battlefield": [(12, "Island"), "Biovisionary"], "hand": ["Sakashima of a Thousand Faces", "Quasiduplicate"]})
    t.mana(U=7)
    t.cast("Sakashima of a Thousand Faces")
    go(t, rules(("copy|enter as", "Adrix")), verbose=True)
    for c in t.zone("p1","battlefield"):
        if ch(t,c).name==ADRIX: print("  ", desc(t,c))
        if t.st.cards[c].name.startswith("Sakashima"): print("   saka abilities", t.abilities(c))
    t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id("Biovisionary","p1","battlefield")])
    go(t, verbose=True)
    print("  bf (expect two legendary Adrix both stay, 4 Biovisionary*)", bf(t))
sec("sakashima as adrix", saka)

def dmajor():
    t = ctable({"battlefield": [(12, "Island")], "hand": ["Double Major"]}, adrix=False)
    t.mana(U=4, G=2)
    aid = t.id(ADRIX, "p1")
    t.act("p1", type="cast_spell", card_id=aid)
    t.act("p1", type="cast_spell", card_id=t.id("Double Major"), targets=[aid])
    go(t, verbose=True)
    for c in t.zone("p1","battlefield"):
        if ch(t,c).name==ADRIX: print("  ", desc(t,c))
    print("  bf (expect Adrix + 1 nonlegendary Adrix* (copy of spell, not doubled since copy-spell isn't 'created token'? 111.1/707.10f: it IS a token but not 'created'))", bf(t))
sec("double major on adrix spell", dmajor)
