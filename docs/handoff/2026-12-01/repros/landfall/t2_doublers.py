"""Annie Joins Up (legendary creature triggers +1) and Elesh Norn, Mother of Machines (ETB-caused triggers +1) on landfall.
usage: t2_doublers.py [annie] [elesh]"""
from lcommon import *
A = "annie" in sys.argv; E = "elesh" in sys.argv
b = [(3, "Plains"), "Tatyova, Benthic Druid", "Lotus Cobra", "Aesi, Tyrant of Gyre Strait"] + (["Annie Joins Up"] if A else []) + (["Elesh Norn, Mother of Machines"] if E else [])
t = ltable({"battlefield": b, "hand": [(3, "Forest")], "library": [(10, "Island")]})
seen = []
def ch(t, d):
    if d.kind == "order":
        seen.append([o.label for o in d.options]); return None
    return None
h0 = len(t.names("p1", "hand")); l0 = lives(t)
play_land(t, t.ids("Forest", "p1", "hand")[0])
stk = [t.st.cards[c].name for c in t.zone(None, "stack")]
d = t.decision(); print("after land: stack", len(stk), "decision", d.kind if d else None, (d.prompt or "")[:100] if d else "", [o.label[:50] for o in d.options] if d else "")
a = time.perf_counter(); settle(t, chooser=ch); dt = time.perf_counter() - a
print(f"settled {dt:.2f}s; order prompts {len(seen)}; lives {lives(t)}; hand {len(t.names('p1','hand'))-h0+1} drawn; pool {pool(t)}")
print("om resolutions in log:", sum(1 for e in t.log_tail(80) if "gained 4" in e or "takes 4" in e), [x for x in t.log_tail(60) if "gained" in x or "takes" in x or "Added" in x or "add" in x.lower()][:12])
print("errors", errs()[:3])
