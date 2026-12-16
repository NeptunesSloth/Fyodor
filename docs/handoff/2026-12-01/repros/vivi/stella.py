"""Loop C: Stella Lee + Shore Up (or Magic Damper) -> unbounded copies; + Storm-Kiln Artist (treasure per copy) [+ Veyran].
usage: stella.py UNTAPPER REPEATS [veyran] [reit=N] [life=N]"""
from vcommon import *
UN = sys.argv[1]; REPS = [int(x) for x in sys.argv[2].split(",") if x]; FL = sys.argv[3:]
LIFE = int(next((f[5:] for f in FL if f.startswith("life=")), "40")); REIT = int(next((f[5:] for f in FL if f.startswith("reit=")), "0"))
bf = [(4, "Island"), (4, "Mountain"), "Stella Lee, Wild Card", "Storm-Kiln Artist"] + (["Veyran, Voice of Duality"] if "veyran" in FL else [])
t = vtable({"battlefield": bf, "hand": ["Opt", "Gitaxian Probe", UN, "Reiterate"]}, life=LIFE)
print("summoning_sick", [t.st.cards[c].name for c in t.hints().get("summoning_sick", [])])
seen = set()
def ch(t, d):
    key = (d.kind, re.sub(r"[0-9a-f]{8,}|\d+", "", d.prompt or "")[:60])
    if key not in seen: seen.add(key); show(t, "ask")
    if d.kind == "order": return order_always(t, d)
    p = d.prompt or ""
    if re.search(r"target", p, re.I):
        r = pick(t, d, r"Stella Lee")
        if r: return r
    return None
t.act("p1", type="set_prefs", auto_target=True)
t.cast("Opt"); settle_to(t, lambda t: not t.zone(None, "stack"), chooser=ch)
t.act("p1", type="cast_spell", card_id=t.id("Gitaxian Probe", "p1", "hand"), targets=["p2"]); settle_to(t, lambda t: not t.zone(None, "stack"), chooser=ch)
print("after 2 spells: lives", lives(t), "treasures", treasures(t), "hand", t.names("p1", "hand"))
stella = t.id("Stella Lee, Wild Card", "p1", "battlefield")
t.act("p1", type="set_prefs", hold_priority=True)
t.act("p1", type="cast_spell", card_id=t.id(UN, "p1", "hand"), targets=[stella])
su = t.ids(UN, "p1", "stack")[0]
settle_to(t, lambda t: t.zone(None, "stack") == [su], chooser=ch)
t.act("p1", type="set_prefs", hold_priority=False)
print("Stella abilities", t.abilities(stella), "tapped", t.st.cards[stella].tapped)
def once(i):
    t.act("p1", type="activate_ability", card_id=stella, ability=t.ab(stella, "Copy target"), targets=[su])
    settle_to(t, lambda t: t.zone(None, "stack") == [su], chooser=ch)
per = timed(once, 5)
print("by hand x5", [round(x, 3) for x in per], "treasures", treasures(t), "stella tapped", t.st.cards[stella].tapped, "counters/pt", t.log_tail(2))
k, labels = period(t, r"^Activate Stella"); print("period", k, labels[-(k or 4):])
for R in REPS:
    a = time.perf_counter()
    try: t.act("p1", type="repeat_sequence", count=k, times=R)
    except Exception as e: print("repeat refused:", e)
    dt = time.perf_counter() - a
    print(f"repeat x{R}: {dt:.2f}s log", t.log_tail(1), "treasures", treasures(t), "objects", objects(t), "errors", errs()[:2])
if REIT:
    # transition: Reiterate with buyback copying the held Shore Up, paid from treasures: a Vivi ping each cast
    print("transition: lives", lives(t), "pool", poolsum(t), "treasures", treasures(t))
    def it(i):
        t.act("p1", type="cast_spell", card_id=t.id("Reiterate", "p1", "hand"), buyback=True, targets=[su])
        settle_to(t, lambda t: t.zone(None, "stack") == [su], chooser=ch)
    per = timed(it, 3); print("reit by hand", [round(x, 2) for x in per], "lives", lives(t), "treasures", treasures(t))
    k, labels = period(t, r"^Cast Reiterate"); print("period", k, labels[-(k or 4):])
    a = time.perf_counter()
    try: t.act("p1", type="repeat_sequence", count=k, times=REIT)
    except Exception as e: print("repeat refused:", e)
    print(f"reit repeat x{REIT}: {time.perf_counter()-a:.2f}s log", t.log_tail(1), "lives", lives(t), "treasures", treasures(t), "winner", t.st.rules.winner)
if t.st.rules.winner is None:
    settle_to(t, lambda t: not t.zone(None, "stack"), chooser=ch)
    print("exit: stack empty, treasures", treasures(t), "stella", t.st.cards[stella].tapped, "lives", lives(t))
print(f"roundtrip {t.roundtrip():.2f}s errors", errs()[:2])
