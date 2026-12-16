"""Finite chains: Past in Flames, Yawgmoth's Will, Cling to Dust escape, Jeska's Will + Reiterate, Ashling magecraft."""
from common import *
WHICH = sys.argv[1:] or ["pif", "yw", "cling", "jeska", "ashling"]
def castable(t): return [t.st.cards[c].name + "@" + t.st.cards[c].zone.split(":")[-1] for c in t.hints().get("castable", [])]
def gy_cast(t, name, **kw):
    cid = t.id(name, "p1", "graveyard"); t.act("p1", type="cast_spell", card_id=cid, **kw); return cid
if "pif" in WHICH:
    print("== Past in Flames")
    t = table({"battlefield": [(6, "Mountain"), (2, "Swamp")], "hand": ["Past in Flames"], "graveyard": ["Dark Ritual", "Seething Song", "Lightning Bolt", "Reiterate"]})
    t.act("p1", type="set_prefs", auto_target=True)
    print(" castable before", castable(t))
    t.cast("Past in Flames"); t.resolve()
    print(" castable after PiF", castable(t))
    try:
        gy_cast(t, "Seething Song"); t.resolve(); gy_cast(t, "Dark Ritual"); t.resolve()
        print(" pool", pool(t), "exile", t.names("p1", "exile"), "gy", t.names("p1", "graveyard"))
        gy_cast(t, "Past in Flames"); t.resolve()  # its own flashback {4}{R}
        print(" PiF flashback ok; exile", t.names("p1", "exile"), "pool", pool(t))
    except Exception as e: print(" FAIL", type(e).__name__, str(e)[:200])
    print(" errors", errs()[:2], "roundtrip", round(t.roundtrip(), 2))
if "yw" in WHICH:
    print("== Yawgmoth's Will")
    t = table({"battlefield": [(4, "Mountain"), (3, "Swamp")], "hand": ["Yawgmoth's Will"], "graveyard": ["Dark Ritual", "Lotus Petal", "Lightning Bolt", "Swamp"]})
    t.act("p1", type="set_prefs", auto_target=True)
    t.cast("Yawgmoth's Will"); t.resolve()
    print(" castable after YW", castable(t), "playable lands", [t.st.cards[c].name for c in t.hints().get("playable_lands", [])])
    try:
        gy_cast(t, "Dark Ritual"); t.resolve(); gy_cast(t, "Lotus Petal"); t.resolve()
        t.act("p1", type="play_land", card_id=t.id("Swamp", "p1", "graveyard"))
        t.activate("Lotus Petal", r"Add"); 
        while t.decision(): t.answer_default()
        print(" pool", pool(t), "exile", t.names("p1", "exile"), "gy", t.names("p1", "graveyard"))
    except Exception as e: print(" FAIL", type(e).__name__, str(e)[:200])
    print(" errors", errs()[:2], "roundtrip", round(t.roundtrip(), 2))
if "cling" in WHICH:
    print("== Cling to Dust escape")
    t = table({"battlefield": [(6, "Swamp")], "graveyard": ["Cling to Dust", "Dark Ritual", "Shock", "Sign in Blood", "Expedite", "Overmaster", "Cremate", "Feign Death", "Lightning Bolt", "Boltwave", "Transpose", "Big Score", "Hexing Squelcher"]})
    h = t.hints(); print(" castable", castable(t), "alt", {t.st.cards[k].name: v for k, v in (h.get("alt_castable") or {}).items()} if isinstance(h.get("alt_castable"), dict) else h.get("alt_castable"))
    for i in range(3):
        try:
            gy_cast(t, "Cling to Dust")
            def ch(t, d):
                if i == 0 and t.decision(): show(t, "cling")
                return None
            t.resolve(ch)
            print(f" escape {i+1}: gy {len(t.zone('p1','graveyard'))} exile {len(t.zone('p1','exile'))} life {t.life('p1')} hand {len(t.zone('p1','hand'))} Cling at {[t.st.cards[c].zone for c in t.ids('Cling to Dust','p1')]}")
        except Exception as e: print(" escape stopped:", str(e)[:150]); break
    print(" errors", errs()[:2], "roundtrip", round(t.roundtrip(), 2))
if "jeska" in WHICH:
    print("== Jeska's Will + Reiterate (Kuja out)")
    t = table({"battlefield": [(12, "Mountain"), (2, "Swamp")], "hand": ["Jeska's Will", "Reiterate"]})
    t.cast(KUJA); t.resolve()
    print(" opp hands", {p: len(t.zone(p, "hand")) for p in ("p2", "p3", "p4")})
    t.act("p1", type="set_prefs", hold_priority=True)
    t.cast("Jeska's Will", modes=[0, 1], targets=["p2"])
    while t.decision(): show(t, "jeska"); t.answer_default()
    js = t.id("Jeska's Will", "p1", "stack")
    t.act("p1", type="set_prefs", hold_priority=False)
    t.act("p1", type="cast_spell", card_id=t.id("Reiterate", "p1", "hand"), buyback=True, targets=[js])
    def ch(t, d):
        show(t, "jr"); return None
    t.resolve(ch)
    print(" pool", pool(t), "exile (may play)", t.names("p1", "exile"), "Reiterate", [t.st.cards[c].zone for c in t.ids("Reiterate", "p1")], "log", t.log_tail(4))
    print(" errors", errs()[:2], "roundtrip", round(t.roundtrip(), 2))
if "ashling" in WHICH:
    print("== Ashling magecraft x3")
    t = table({"battlefield": [(8, "Mountain"), "Ashling, Flame Dancer"], "hand": ["Shock", "Lightning Bolt", "Expedite", (3, "Swamp")]})
    t.act("p1", type="set_prefs", auto_target=True)
    for nm in ("Shock", "Lightning Bolt", "Expedite"):
        t.cast(nm, targets=["p2"] if nm != "Expedite" else [t.id("Ashling, Flame Dancer", "p1", "battlefield")])
        t.resolve(rules((r"Discard", "Swamp")))
        print(f" after {nm}: lives {lives(t)} pool {pool(t)}")
    t.act("p1", type="pass_priority"); 
    print(" errors", errs()[:2], "roundtrip", round(t.roundtrip(), 2))
