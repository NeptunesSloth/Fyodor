"""Loop B: Hullbreaker Horror + Sol Ring + Arcane Signet (+ Helm of Awakening) + Vivi pings (+ Displacer Kitten optional).
usage: hull.py REPEATS [helm] [life=N] [exit]"""
from vcommon import *
REPS = [int(x) for x in sys.argv[1].split(",") if x]; FL = sys.argv[2:]
LIFE = int(next((f[5:] for f in FL if f.startswith("life=")), "40"))
bf = [(3, "Island"), (3, "Mountain"), "Hullbreaker Horror", "Sol Ring"] + (["Helm of Awakening"] if "helm" in FL else [])
t = vtable({"battlefield": bf, "hand": ["Arcane Signet", "Opt"]}, life=LIFE)
t.act("p1", type="set_prefs", auto_target=True)
WANT = ["Sol Ring"]
seen = set()
def ch(t, d):
    key = (d.kind, re.sub(r"[0-9a-f]{8,}", "", d.prompt or "")[:60])
    if key not in seen:
        seen.add(key); show(t, "ask")
    if d.kind == "order": return order_always(t, d)
    p = d.prompt or ""
    if re.search(r"choose up to one|mode", p, re.I):
        return pick(t, d, r"nonland permanent")
    if re.search(r"target", p, re.I):
        return pick(t, d, WANT[0])
    if re.search(r"mana|color", p, re.I):
        return pick(t, d, r"\{R\}|red|R")
    return None
def tap(name):
    t.activate(t.ids(name, "p1", "battlefield")[0], 0)
    settle_to(t, lambda t: True, chooser=ch)
def once(i):
    p0 = poolsum(t)
    tap("Sol Ring")
    WANT[0] = "Sol Ring"
    t.cast(t.id("Arcane Signet", "p1", "hand"))
    settle_to(t, lambda t: not t.zone(None, "stack"), chooser=ch)
    tap("Arcane Signet")
    WANT[0] = "Arcane Signet"
    t.cast(t.id("Sol Ring", "p1", "hand"))
    settle_to(t, lambda t: not t.zone(None, "stack"), chooser=ch)
    return None
for i in range(5):
    a = time.perf_counter(); p0 = poolsum(t)
    once(i)
    print(f" iter {i}: {time.perf_counter()-a:.2f}s pool {p0}->{poolsum(t)} lives", lives(t), "vivi", vpow(t)[1], "Signet in", [t.st.cards[c].zone for c in t.ids("Arcane Signet", "p1")], "Sol", [t.st.cards[c].zone + (" T" if t.st.cards[c].tapped else "") for c in t.ids("Sol Ring", "p1")])
print("errors", errs()[:3])
rec = t.st.rules.recent["p1"]
labels = t.view()["rules"]["repeatable"]
print("labels", labels[-30:])
starts = [i for i, l in enumerate(labels) if re.search(r"Sol Ring", l) and not re.search(r"Cast|Choose", l)]
k = len(labels) - starts[-1] if starts else None
print("period k", k, labels[-(k or 8):])
for R in REPS:
    if not k: break
    a = time.perf_counter()
    try: t.act("p1", type="repeat_sequence", count=k, times=R)
    except Exception as e: print("repeat refused:", e)
    dt = time.perf_counter() - a
    print(f"repeat x{R}: {dt:.2f}s log", t.log_tail(1), "pool", poolsum(t), "lives", lives(t), "vivi", vpow(t)[1], "winner", t.st.rules.winner, "objects", objects(t), "errors", errs()[:2])
    if t.st.rules.winner: break
if "exit" in FL and t.st.rules.winner is None:
    WANT[0] = "Sol Ring"
    print("exit: hand", t.names("p1", "hand"), "pool", pool(t))
    t.cast("Opt"); settle_to(t, lambda t: not t.zone(None, "stack"), chooser=ch)
    print("after Opt lives", lives(t))
print(f"roundtrip {t.roundtrip():.2f}s errors", errs()[:2])
r = t.st.rules
sizes = {k: len(json.dumps(v, default=str)) for k, v in r.model_dump(mode="json").items()}
print("rules json total", sum(sizes.values()), "biggest fields", sorted(sizes.items(), key=lambda x: -x[1])[:6], "log entries", len(t.st.log), "cards", len(t.st.cards))
from app.rules.plan import MARK_EXCLUDES
mk = json.loads(type(t.st.rules).__pydantic_serializer__.to_json(t.st.rules, exclude=MARK_EXCLUDES, warnings=False))
msz = {k: len(json.dumps(v)) for k, v in mk.items()}
print("mark json", sum(msz.values()), sorted(msz.items(), key=lambda x: -x[1])[:8], "players", sum(len(p.model_dump_json()) for p in t.st.players.values()))
