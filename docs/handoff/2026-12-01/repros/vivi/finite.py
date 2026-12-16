"""Finite chains: Displacer Kitten + Sol Ring + free spells; Kitten blinking Vivi (once-per-turn on a new object, counters lost);
Marvin / Quicksilver Elemental copying Vivi's mana ability; Mizzix's Mastery overload; Harmonic Prodigy + Veyran doubling Vivi.
usage: finite.py WHICH"""
from vcommon import *
W = sys.argv[1]
seen = set()
def ch(t, d):
    key = (d.kind, re.sub(r"[0-9a-f]{8,}|\d+", "", d.prompt or "")[:60])
    if key not in seen: seen.add(key); show(t, "ask")
    if d.kind == "order": return order_always(t, d)
    return None
def done(t): return not t.zone(None, "stack")
if W == "kitten":
    t = vtable({"battlefield": [(3, "Island"), (3, "Mountain"), "Displacer Kitten", "Sol Ring"], "hand": ["Fierce Guardianship", "Deflecting Swat", "Gitaxian Probe", "Opt", "Opt"]})
    sol = t.id("Sol Ring", "p1", "battlefield")
    def kch(t, d):
        if re.search(r"exile up to one|target nonland|Displacer Kitten", d.prompt or "", re.I) or (d.source_id and t.st.cards.get(d.source_id) and t.st.cards[d.source_id].name == "Displacer Kitten" and d.kind != "order"):
            r = pick(t, d, WANT[0]); show(t, "kitten")
            if r: return r
        return ch(t, d)
    WANT = ["Sol Ring"]
    t.activate(sol, 0); print("pool after Sol tap", pool(t))
    t.act("p1", type="set_prefs", hold_priority=False)
    t.act("p1", type="cast_spell", card_id=t.id("Gitaxian Probe", "p1", "hand"), targets=["p2"])
    settle_to(t, done, chooser=kch)
    print("after Probe (paid?) life", lives(t), "pool", pool(t), "Sol Ring", [(t.st.cards[c].zone, t.st.cards[c].tapped) for c in t.ids("Sol Ring", "p1")], "log", t.log_tail(4))
    # Vivi: activate with power 1, then let Kitten blink Vivi; try again
    print("vivi", vpow(t)); t.activate(VIVI, "Add X"); settle_to(t, done, chooser=ch); print("pool", pool(t))
    WANT[0] = VIVI
    t.cast(t.ids("Opt", "p1", "hand")[0]); settle_to(t, done, chooser=kch)
    print("after Opt w/ Vivi blinked: vivi", vpow(t), "lives", lives(t), "log", t.log_tail(5))
    try: t.activate(VIVI, "Add X"); settle_to(t, done, chooser=ch); print("Vivi re-activated on new object (ok, 400.7), pool", pool(t))
    except Exception as e: print("Vivi new object activation refused:", e)
    # free spells while controlling a commander: Fierce Guardianship countering our own Opt
    WANT[0] = "Sol Ring"
    t.act("p1", type="set_prefs", hold_priority=True)
    t.cast(t.ids("Opt", "p1", "hand")[0]); opt = t.ids("Opt", "p1", "stack")[0]
    settle_to(t, lambda t: t.zone(None, "stack") == [opt], chooser=kch)
    print("free_castable hint", [t.st.cards[c].name for c in t.hints().get("free_castable", [])], "hints", {k: v for k, v in t.hints().items() if k in ("free_castable",)})
    try:
        t.act("p1", type="cast_spell", card_id=t.id("Deflecting Swat", "p1", "hand"), targets=[opt], free=True); print("Swat cast free=True")
    except Exception as e:
        print("swat alt free refused:", e)
        t.act("p1", type="cast_spell", card_id=t.id("Deflecting Swat", "p1", "hand"), targets=[opt])
    t.act("p1", type="set_prefs", hold_priority=False)
    settle_to(t, done, chooser=kch)
    print("after Swat: pool", pool(t), "lives", lives(t), "Sol", [(t.st.cards[c].tapped) for c in t.ids("Sol Ring", "p1")], "log", t.log_tail(6))
elif W == "marvin":
    t = vtable({"battlefield": [(3, "Island"), (3, "Mountain"), "Marvin, Murderous Mimic", "Quicksilver Elemental", "Stella Lee, Wild Card"], "hand": ["Opt", "Opt", "Gitaxian Probe"]})
    m = t.id("Marvin, Murderous Mimic", "p1", "battlefield")
    for _ in range(2): t.cast(t.ids("Opt", "p1", "hand")[0]); settle_to(t, done, chooser=ch)
    print("vivi", vpow(t), "Marvin abilities", t.abilities(m))
    from app.rules.layers import derive
    c = t.st.cards[m]; chm = derive(t.st, c, chars.of(c, cards), cards) if False else None
    try:
        t.activate(m, "Add X"); settle_to(t, done, chooser=ch); print("Marvin's Vivi mana: pool", pool(t), t.log_tail(2))
    except Exception as e: print("Marvin Vivi ability refused:", e)
    q = t.id("Quicksilver Elemental", "p1", "battlefield")
    t.mana("p1", U=1)
    t.activate(q, "gains all"); settle_to(t, done, chooser=rules((r"target", VIVI), fallback=ch))
    print("Quicksilver abilities", t.abilities(q))
    try:
        t.activate(q, "Add X"); settle_to(t, done, chooser=ch); print("QE's Vivi mana: pool", pool(t), t.log_tail(2))
    except Exception as e: print("QE Vivi ability refused:", e)
elif W == "mizzix":
    t = vtable({"battlefield": [(5, "Island"), (5, "Mountain"), "Sol Ring", "Harmonic Prodigy", "Veyran, Voice of Duality"],
                "graveyard": ["Opt", "Preordain", "Brainstorm", "Expedite", "Crimson Wisps", "Seething Song", "Frantic Search", "Windfall"], "hand": ["Mizzix's Mastery"]})
    t.act("p1", type="set_prefs", auto_target=True)
    a = time.perf_counter(); n = [0]
    def mch(t, d):
        n[0] += 1
        if d.kind == "order": return {"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options][:d.max_choices]}
        if "Choose a spell to cast" in (d.prompt or "") and d.options:
            if n[0] < 3: show(t, "mizzix-cast")
            return {"type": "choose", "decision_id": d.id, "option_ids": [d.options[0].id]}
        if n[0] < 40 and (d.kind, (d.prompt or "")[:30]) not in seen: seen.add((d.kind, (d.prompt or "")[:30])); show(t, "mizzix")
        return None
    h = t.hints(); mm = t.id("Mizzix's Mastery", "p1", "hand")
    print("alt_castable hint", h.get("alt_castable"))
    alts = (h.get("alt_castable") or {}).get(mm) if isinstance(h.get("alt_castable"), dict) else None
    print("Mastery alts", alts)
    ac = alts[0] if isinstance(alts, list) and alts and isinstance(alts[0], str) else (alts[0].get("id") if isinstance(alts, list) and alts else None)
    t.act("p1", type="cast_spell", card_id=mm, alt_cost=ac)
    settle_to(t, done, chooser=mch, limit=3000)
    print(f"Mizzix overload {time.perf_counter()-a:.2f}s questions {n[0]}: lives", lives(t), "vivi", vpow(t), "Mastery", [t.st.cards[c].zone for c in t.ids("Mizzix's Mastery", "p1")], "log", t.log_tail(4))
elif W == "doubling":
    t = vtable({"battlefield": [(5, "Island"), (5, "Mountain"), "Harmonic Prodigy", "Veyran, Voice of Duality", "Niv-Mizzet, Parun"], "hand": ["Opt", "Sol Ring"]})
    t.cast("Sol Ring"); settle_to(t, done, chooser=rules((r"target|damage", "p2"), fallback=ch))
    print("Sol Ring (artifact, Prodigy x2): lives", lives(t), "vivi", vpow(t))
    t.cast("Opt"); settle_to(t, done, chooser=rules((r"target|damage", "p3"), fallback=ch))
    print("Opt (instant: Prodigy x2 * Veyran x2 = 4 Vivi triggers; Niv cast-draw 4 -> 4+1 draws pings): lives", lives(t), "vivi", vpow(t), "log", t.log_tail(3))
print(f"roundtrip {t.roundtrip():.2f}s errors", errs()[:3])
