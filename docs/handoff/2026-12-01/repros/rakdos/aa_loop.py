"""Aggravated Assault + Sword of Feast and Famine: a loop that spans steps (732.2a). usage: aa_loop.py N"""
from common import *
N = int(sys.argv[1])
t = table({"battlefield": [(7, "Mountain"), "Aggravated Assault", "Sword of Feast and Famine", "Llanowar Elves"]}, players=2)
sw = t.id("Sword of Feast and Famine"); el = t.id("Llanowar Elves")
t.activate(sw, r"Equip"); 
while t.decision(): show(t, "eq"); t.s.perform("p1", pick(t, t.decision(), "Llanowar"))
t.resolve()
print("attached", t.st.cards[sw].attached_to == el, "pool", pool(t), "phase", t.st.turn.phase)
def once():
    t.activate(t.id("Aggravated Assault"), r"Untap")
    for _ in range(40):
        TR.append((t.st.turn.phase, t.st.rules.priority, bool(t.decision()), len(t.zone(None, "stack"))))
        d = t.decision()
        if d is not None:
            if d.kind == "declare_attackers":
                t.act("p1", type="declare_attackers", attackers=[{"card_id": el, "target": "p2"}]); _seen[0] = True; continue
            if d.player != "p1": t.answer_default(d); continue
            show(t, "?"); t.answer_default(d); continue
        if t.st.rules.priority != "p1": t.act(t.st.rules.priority, type="pass_priority"); continue
        if t.st.turn.phase.startswith("main") and not t.zone(None, "stack") and t.st.rules.priority == "p1" and _seen[0]: return
        t.act("p1", type="pass_priority")
_seen = [False]; TR = []
for i in range(2):
    _seen[0] = False; once(); print(TR[-6:]); print("hand loop", i, "prio", t.st.rules.priority, t.decision(), stack(t), "phase", t.st.turn.phase, "untapped lands", sum(1 for c in t.zone("p1","battlefield") if t.st.cards[c].name=="Mountain" and not t.st.cards[c].tapped), "p2 hand", len(t.zone("p2","hand")), "life p2", t.life("p2"))
print(TR)
rec = t.st.rules.recent["p1"]; k = next(i for i in range(1, len(rec)+1) if rec[-i]["type"] == "activate_ability")
print("seq", [p["type"] for p in rec[-k:]])
try: t.act("p1", type="repeat_sequence", count=k, times=N)
except Exception as e: print("repeat refused:", e)
print("after: phase", t.st.turn.phase, "life p2", t.life("p2"), "log", t.log_tail(1), "errors", errs()[:2])
