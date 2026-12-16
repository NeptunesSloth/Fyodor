import sys; sys.argv = ["x", "10", "20"]
import app.rules.engine as E
o1, o2, oq = E._same_roles, E._stand_in, E.question_key
def sr(plan, d, wanted, *a):
    r = o1(plan, d, wanted, *a); print("  _same_roles", d.prompt[:50], [plan.state.cards[w].name if w in plan.state.cards else w for w in wanted], "->", r); return r
def si(plan, d, wanted, *a):
    r = o2(plan, d, wanted, *a); print("  _stand_in", d.prompt[:50], "->", r); return r
E._same_roles, E._stand_in = sr, si
exec(open("t7_forays.py").read())
