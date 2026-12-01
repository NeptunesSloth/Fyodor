"""Batch of the deck's copy cards with Adrix out. Each section prints expected vs actual."""
from ccommon import *
import traceback
ONLY = sys.argv[1:]
def sec(name, fn):
    if ONLY and not any(o in name for o in ONLY): return
    print("==", name, flush=True); a = time.perf_counter()
    try: fn()
    except Exception as e:
        print("  EXC", type(e).__name__, str(e)[:300]); traceback.print_exc(limit=3)
    print("   errs", errs()[:3], f"{time.perf_counter()-a:.2f}s", flush=True)

def to_phase(t, phases, chooser=None, n=80):
    for _ in range(n):
        if t.st.turn.phase in phases and not t.zone(None, "stack") and t.decision() is None: return
        d = t.decision()
        if d is not None:
            p = chooser(t, d) if chooser else None
            if p is None: t.answer_default(d)
            else: t.s.perform(decider_of(t.st, d), p)
            continue
        t.act(t.st.rules.priority, type="pass_priority")
    raise AssertionError(f"never reached {phases}; at {t.st.turn.phase}")

V = lambda tt, d: (show(tt, "q"), None)[1]

def blob():
    t = ctable({"battlefield": [(8, "Island"), "Biowaste Blob", "Extravagant Replication"]})
    # Adrix is p1's commander on the battlefield -> "if you control a commander" true
    to_phase(t, ("upkeep",), V, 200)  # p2 turn
    to_phase(t, ("main1",), V, 200)
    while t.st.turn.active_player != "p1": to_phase(t, ("main1",), V, 200); t.act(t.st.rules.priority, type="pass_priority") if t.st.turn.active_player != "p1" else None
    print("  turn", t.st.turn.number, t.st.turn.active_player, t.st.turn.phase, "bf", bf(t))
    print("  expect: Blob trigger makes 2 Blob* (Adrix), Extravagant makes 2 copies of chosen target (default target)")
sec("biowaste blob + extravagant replication upkeep", blob)

def mystic():
    t = ctable({"battlefield": [(12, "Island"), "Craterhoof Behemoth"], "hand": ["Mystic Reflection", "Quasiduplicate", "Biovisionary"]})
    t.mana(U=8, G=1)
    t.act("p1", type="cast_spell", card_id=t.id("Mystic Reflection"), targets=[t.id("Craterhoof Behemoth", "p1", "battlefield")])
    go(t, V)
    t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id(ADRIX, "p1", "battlefield")])
    go(t, V)
    print("  bf (expect 2 Craterhoof* tokens: Quasi on Adrix x2 -> both enter as Hoof copies (Mystic Reflection, 614.1c), no legend rule)", bf(t))
    t.cast("Biovisionary"); go(t, V)
    print("  bf (Biovisionary enters as itself, reflection used up)", bf(t))
sec("mystic reflection", mystic)

def octo():
    t = ctable({"battlefield": [(12, "Island"), "Octomancer", "Biovisionary"], "hand": ["Quasiduplicate"]})
    t.mana(U=3)
    t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[t.id("Biovisionary", "p1", "battlefield")])
    go(t, V)
    to_phase(t, ("end",), V)
    go(t, V)
    print("  bf (expect 2 Bio* from Quasi, +2 from Octomancer end step -> 4 Bio*, +1 nontoken = 5 named -> Biovisionary also triggers if order ok)", bf(t), "winner", t.st.rules.winner)
sec("octomancer end step", octo)

def council():
    t = ctable({"battlefield": [(12, "Island"), "Council of Reeds"], "hand": ["Counterspell", "Pongify"]})
    t.mana(U=1)
    t.act("p1", type="cast_spell", card_id=t.id("Pongify"), targets=[t.id("Council of Reeds", "p1", "battlefield")] ) if False else None
    # cast a noncreature spell: Pongify on an opp creature? use Rapid-free: target our own Biovisionary not present; use Pongify on Council? no.
    opp = [c for c in t.zone("p2", "battlefield")]
    print("  (needs noncreature spell; using Pongify on Adrix would lose doubler) -- casting Pongify on p2 commander if on bf:", opp[:1])
    to_phase(t, ("beginning_of_combat", "combat_begin", "declare_attackers"), V, 10)
    print("  phase", t.st.turn.phase, "bf (no noncreature spell cast -> no copy)", bf(t))
sec("council of reeds", council)

def dopp():
    t = ctable({"battlefield": [(20, "Island"), "Biovisionary", "Scute Swarm"], "hand": ["Doppelgang"]})
    t.mana(U=10, G=1)
    t.act("p1", type="cast_spell", card_id=t.id("Doppelgang"), x_value=2, targets=[t.id("Biovisionary", "p1", "battlefield"), t.id("Scute Swarm", "p1", "battlefield")])
    go(t, V)
    print("  bf (expect 4 Bio* + 4 Scute* : X=2 tokens each, doubled)", bf(t))
sec("doppelgang x=2", dopp)

def echo():
    t = ctable({"battlefield": [(12, "Island"), "Biovisionary"], "hand": ["Echocasting Symposium"]})
    t.mana(U=6)
    t.act("p1", type="cast_spell", card_id=t.id("Echocasting Symposium"), targets=["p2", t.id("Biovisionary", "p1", "battlefield")], target_counts=[1, 1])
    go(t, V)
    print("  p1", bf(t), "p2", bf(t, "p2"), "(expect p2 gets 1 Bio* -- Adrix only doubles under your control)")
    print("  exile", t.names("p1", "exile"))
sec("echocasting symposium to opponent", echo)

def reptech():
    t = ctable({"battlefield": [(12, "Island"), "Biovisionary"], "hand": ["Replication Technique"]})
    t.mana(U=5)
    t.act("p1", type="cast_spell", card_id=t.id("Replication Technique"), targets=[t.id("Biovisionary", "p1", "battlefield")])
    go(t, rules(("demonstrate|copy it", "yes|copy"), ), verbose=True)
    print("  p1", bf(t), "p2", bf(t, "p2"), "(expect p1 4 Bio* if demonstrated (2 spells x2); p2 copy targets a permanent p2 controls)")
sec("replication technique demonstrate", reptech)

def reef():
    t = ctable({"battlefield": [(12, "Island"), "Reef Worm"], "hand": ["Pongify"]})
    t.mana(U=3)
    t.act("p1", type="cast_spell", card_id=t.id("Pongify"), targets=[t.id("Reef Worm", "p1", "battlefield")])
    go(t, V)
    print("  bf (expect 2 Fish* + 2 Ape*)", bf(t))
    fish = [c for c in t.zone("p1", "battlefield") if ch(t, c).name == "Fish"]
    print("  fish abilities", [a[2] for a in t.abilities(fish[0])] if fish else None)
    t.mana(U=1)
    t.act("p1", type="move", card_ids=[fish[0]], to={"zone": "graveyard", "player": "p1"}) if False else None
sec("reef worm + pongify", reef)

def avenger():
    t = ctable({"battlefield": [(7, "Forest")], "hand": ["Avenger of Zendikar", "Forest"]})
    t.mana(G=7)
    t.cast("Avenger of Zendikar"); go(t, V)
    print("  bf (expect 14 Plant* : 7 lands x2)", bf(t))
    t.act("p1", type="play_land", card_id=t.id("Forest", "p1", "hand")); go(t, rules(("may|put", "yes|put|apply")), verbose=True)
    pl = [c for c in t.zone("p1", "battlefield") if ch(t, c).name == "Plant"]
    print("  plant", desc(t, pl[0]))
sec("avenger of zendikar", avenger)

def relm():
    t = ctable({"battlefield": [(12, "Island"), "Scute Swarm"], "hand": ["Relm's Sketching"]})
    t.mana(U=4)
    t.act("p1", type="cast_spell", card_id=t.id("Relm's Sketching"), targets=[t.id("Island", "p1", "battlefield")])
    go(t, V)
    print("  bf (expect 2 Island* tokens -> 2 landfall -> Scute (14 lands) 2x2 = 4 Scute*)", bf(t))
sec("relm's sketching on land + scute", relm)

def copyofcopy():
    t = ctable({"battlefield": [(14, "Island"), "Biovisionary"], "hand": ["Sakashima of a Thousand Faces", "Spark Double", "Quasiduplicate"]})
    t.mana(U=11)
    t.cast("Sakashima of a Thousand Faces"); go(t, rules(("copy|enter as", "Biovisionary")))
    sk = t.id("Sakashima of a Thousand Faces", "p1", "battlefield")
    print("  saka:", desc(t, sk))
    t.act("p1", type="cast_spell", card_id=t.id("Quasiduplicate"), targets=[sk]); go(t, V)
    t.cast("Spark Double"); go(t, rules(("copy|enter as", "Sakashima of a Thousand Faces \\(|Biovisionary.*Sakashima")), verbose=True)
    for c in t.zone("p1", "battlefield"):
        x = ch(t, c)
        if x.name == "Biovisionary": print("   ", desc(t, c), [a[2][:40] for a in t.abilities(c)])
    print("  expect (707.2/706.2 copiable values incl. Sakashima's except-clause): token copies of Saka-as-Bio are Biovisionary w/ legend-rule static and legendary; Spark copy nonlegendary + counter; total Biovisionary >=4 -> win at end")
sec("copy of a copy (Sakashima as Biovisionary)", copyofcopy)

def quantum():
    t = ctable({"battlefield": [(12, "Island"), "Biovisionary"], "hand": ["Quantum Misalignment"]})
    t.mana(U=5)
    t.act("p1", type="cast_spell", card_id=t.id("Quantum Misalignment"), targets=[t.id(ADRIX, "p1", "battlefield")])
    go(t, V)
    print("  bf (expect 2 nonlegendary Adrix* tokens, three doublers)", bf(t), "exile", t.names("p1", "exile"))
sec("quantum misalignment on adrix", quantum)

def biomancy():
    t = ctable({"battlefield": [(12, "Island"), "Craterhoof Behemoth"], "hand": ["Aggressive Biomancy"]}, players=2)
    t.mana(U=6, G=1)
    t.act("p1", type="cast_spell", card_id=t.id("Aggressive Biomancy"), x_value=2, targets=[t.id("Craterhoof Behemoth", "p1", "battlefield")])
    go(t, V)
    print("  bf (expect 4 Craterhoof* each with fight ETB; 4 Hoof ETBs)", bf(t), "p2", bf(t, "p2"))
sec("aggressive biomancy x=2", biomancy)

def mister():
    t = ctable({"battlefield": [(12, "Island"), "Mister Fantastic, Reed Richards", "Biovisionary"], "hand": ["Rite of Replication"]})
    t.mana(U=9)
    h0 = len(t.zone("p1", "hand"))
    t.act("p1", type="cast_spell", card_id=t.id("Rite of Replication"), kicker=1, targets=[t.id("Biovisionary", "p1", "battlefield")])
    go(t, rules(("draw", "yes|draw")), verbose=True)
    print("  hand", h0, "->", len(t.zone("p1", "hand")), "(expect -1 spell +1 draw: one trigger for the batch of 10, 603.2c)")
sec("mister fantastic batch", mister)
