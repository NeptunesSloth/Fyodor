"""Biowaste Blob + Extravagant Replication + Adrix across upkeeps: count Blob triggers per upkeep and Blobs after."""
from ccommon import *
t = ctable({"battlefield": [(8, "Island"), "Biowaste Blob", "Extravagant Replication"]})
def blobs(): return sum((t.st.cards[c].quantity or 1) for c in t.zone("p1", "battlefield") if ch(t, c).name == "Biowaste Blob")
print("start turn", t.st.turn.number, t.st.turn.active_player, t.st.turn.phase, "blobs", blobs())
last = None
def chooser(tt, d):
    if d.kind == "declare_attackers":
        return None
    if d.kind == "order":
        print(f"   order prompt T{tt.st.turn.number} {tt.st.turn.active_player} {tt.st.turn.phase}: {len(d.options)} triggers:",
              {k: sum(1 for o in d.options if o.label.startswith(k)) for k in ("Biowaste", "Extravagant")}, "blobs on bf", blobs())
        return {"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options]}
    if "Extravagant" in (d.prompt or ""):
        return pick(tt, d, "Biowaste")
    return None
for _ in range(3000):
    tn = (t.st.turn.number, t.st.turn.phase)
    if tn != last:
        if t.st.turn.phase in ("upkeep", "draw"):
            print(f" T{t.st.turn.number} {t.st.turn.active_player} {t.st.turn.phase} blobs={blobs()} stack={len(t.zone(None,'stack'))}")
        last = tn
    if t.st.turn.number >= 6: break
    d = t.decision()
    if d is not None:
        p = chooser(t, d)
        if p is None: t.answer_default(d)
        else: t.s.perform(decider_of(t.st, d), p)
        continue
    t.act(t.st.rules.priority, type="pass_priority")
print("end blobs", blobs(), "errs", errs()[:2])
print("expected: each p1 upkeep: n Blob triggers (n=blobs) -> 2n new, + Extravagant 2 -> 3n+2; none on p2's upkeep")
