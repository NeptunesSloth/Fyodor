"""Loop A: Reiterate (buyback) + Seething Song + Storm-Kiln Artist (or cost reducers) + Vivi pings.
usage: reit_ss.py REPEATS(comma) [kiln] [ruby] [helm] [mentor] [prodigy] [veyran] [nohand] [exit] [rite]"""
from vcommon import *
REPS = [int(x) for x in sys.argv[1].split(",") if x]; FL = sys.argv[2:]
bf = [(5, "Island"), (5, "Mountain")]
for f, n in (("kiln", "Storm-Kiln Artist"), ("ruby", "Ruby Medallion"), ("helm", "Helm of Awakening"), ("mentor", "Stormcatch Mentor"),
             ("prodigy", "Harmonic Prodigy"), ("veyran", "Veyran, Voice of Duality"), ("rite", "Rite of the Dragoncaller"), ("archmage", "Archmage of Runes")):
    if f in FL: bf.append(n)
LIFE = int(next((f[5:] for f in FL if f.startswith("life=")), "40"))
t = vtable({"battlefield": bf, "hand": ["Seething Song", "Reiterate", "Opt"]}, life=LIFE)
print("cost_now", {t.st.cards[k].name: v for k, v in (t.hints().get("cost_now") or {}).items()}, "castable", [t.st.cards[c].name for c in t.hints().get("castable", [])])
t.act("p1", type="set_prefs", auto_target=True)
t.act("p1", type="set_prefs", hold_priority=True)
a = time.perf_counter()
t.cast("Seething Song")
ss = t.ids("Seething Song", "p1", "stack")[0]
settle_to(t, lambda t: t.zone(None, "stack") == [ss], verbose=True, chooser=(order_always if "remember" in FL else None))
t.act("p1", type="set_prefs", hold_priority=False)
print(f"SS cast+settle {time.perf_counter()-a:.2f}s pool", pool(t), "treasures", treasures(t), "lives", lives(t), "vivi", vpow(t))
def untapped(): return sum(1 for c in t.zone("p1", "battlefield") if not t.st.cards[c].tapped and t.st.cards[c].name in ("Island", "Mountain"))
hist = []
def once(i):
    b = (poolsum(t), treasures(t), untapped())
    t.act("p1", type="cast_spell", card_id=t.id("Reiterate", "p1", "hand"), buyback=True, targets=[ss])
    settle_to(t, lambda t: t.zone(None, "stack") == [ss], verbose=(i == 0), chooser=(order_always if "remember" in FL else None))
    hist.append((b, (poolsum(t), treasures(t), untapped())))
per = timed(once, 5)
print("by hand per-iter", [round(x, 3) for x in per])
print("  (pool,treasures,untapped lands) before->after:", hist)
print("  lives", lives(t), "vivi", vpow(t), "Reiterate", [t.st.cards[c].zone for c in t.ids("Reiterate", "p1")], "errors", errs()[:2])
rec = t.st.rules.recent["p1"]; k = next(i for i in range(1, len(rec)+1) if rec[-i]["type"] == "cast_spell")
print("sequence k", k, [p["type"] for p in rec[-k:]], "repeatable labels", t.view()["rules"]["repeatable"][-k:])
for R in REPS:
    a = time.perf_counter()
    try:
        t.act("p1", type="repeat_sequence", count=k, times=R)
    except Exception as e: print("repeat refused", e)
    dt = time.perf_counter() - a
    print(f"repeat x{R}: {dt:.2f}s ({dt/max(R,1):.3f}s/iter nominal) log", t.log_tail(1), "pool", poolsum(t), "treasures", treasures(t), "lives", lives(t), "vivi", vpow(t), "winner", t.st.rules.winner, "lost", list(getattr(t.st.rules, 'lost', []) or []))
    print("  objects", objects(t), "errors", errs()[:2])
    if t.st.rules.winner is not None: break
if "exit" in FL and t.st.rules.winner is None:
    # stop: let SS resolve, keep the mana, cast Opt as a further ping, go to end step
    settle_to(t, lambda t: not t.zone(None, "stack"))
    print("exit: stack empty; pool", pool(t), "treasures", treasures(t), "lives", lives(t))
    t.cast("Opt"); settle_to(t, lambda t: not t.zone(None, "stack"))
    print("after Opt lives", lives(t), "vivi", vpow(t))
    a = time.perf_counter(); print(f"roundtrip mid-turn {t.roundtrip():.2f}s")
    # pass to end of turn
    n = 0
    while t.st.turn.active_player == "p1" and n < 50:
        n += 1
        if t.decision(): show(t, "eot"); t.answer_default(); continue
        t.act(t.st.rules.priority, type="pass_priority")
    print("now turn", t.st.turn.number, t.st.turn.active_player, t.st.turn.phase, "pool p1", pool(t), "treasures", treasures(t), "Vivi pow", vpow(t), "log", t.log_tail(5))
print(f"roundtrip {t.roundtrip():.2f}s; errors", errs()[:3])
from app.rules.plan import MARK_EXCLUDES
mk = json.loads(type(t.st.rules).__pydantic_serializer__.to_json(t.st.rules, exclude=MARK_EXCLUDES, warnings=False))
msz = {k: len(json.dumps(v)) for k, v in mk.items()}
print("mark json", sum(msz.values()), sorted(msz.items(), key=lambda x: -x[1])[:8], "players", sum(len(p.model_dump_json()) for p in t.st.players.values()))
full = json.loads(t.st.rules.model_dump_json()); print("rules", sorted(((k, len(json.dumps(v))) for k, v in full.items()), key=lambda x: -x[1])[:8])
import collections
print("effects", len(t.st.rules.effects), collections.Counter((e.label or "")[:50] + "|" + str(e.duration) + "|" + str(e.layer) for e in t.st.rules.effects).most_common(5))
e0 = t.st.rules.effects[-1]; print("sample", {k: v for k, v in e0.model_dump(mode="json").items() if v not in (None, [], {}, False, "", 0)})
