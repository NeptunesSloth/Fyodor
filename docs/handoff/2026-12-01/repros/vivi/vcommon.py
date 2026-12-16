import sys, os
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "rakdos"))
from common import *
VIVI = "Vivi Ornitier"
VCMDS = [VIVI, "Kenrith, the Returned King", "Najeela, the Blade-Blossom", "Golos, Tireless Pilgrim"]

def vtable(p1, players=4, vivi=True, **kw):
    spec = {"p1": dict(p1)}
    spec["p1"].setdefault("filler", "Island")
    spec["p1"].setdefault("filler_n", 30)
    t = T(spec, players=players, commanders=VCMDS, **kw)
    if vivi:
        vid = [c.id for c in t.st.cards.values() if c.name == VIVI and c.owner == "p1"][0]
        t.act("p1", type="move", card_ids=[vid], to={"zone": "battlefield", "player": "p1"})
        while t.decision() is not None: t.answer_default()
    return t

def vivi(t):
    return t.st.cards[t.id(VIVI, "p1", "battlefield")]

def vpow(t):
    from app.rules.layers import derive
    from app.rules import characteristics as chars
    c = vivi(t); ch = derive(t.st, c, chars.of(c, cards), cards)
    return ch.power, c.counters

def settle_to(t, cond, limit=200, chooser=None, verbose=False):
    g = 0
    while g < limit:
        g += 1
        d = t.decision()
        if d is None and cond(t): return g
        if d is not None:
            if verbose: show(t, "settle")
            p = chooser(t, d) if chooser else None
            if p is None: t.answer_default(d)
            else: t.s.perform(decider_of(t.st, d), p)
            continue
        if not t.zone(None, "stack"): return g
        t.act(t.st.rules.priority, type="pass_priority")
    raise AssertionError("settle_to: limit")

def treasures(t):
    return tokens(t, "Treasure")

def order_always(t, d):
    """answer a trigger-order prompt with 'always use this order' (603.3b memory), options in offered order"""
    if d.kind == "order":
        return {"type": "choose", "decision_id": d.id, "option_ids": [o.id for o in d.options][:d.max_choices], "remember": "always_order"}
    return None

def period(t, start_re):
    labels = t.view()["rules"]["repeatable"]
    starts = [i for i, l in enumerate(labels) if re.search(start_re, l)]
    return (len(labels) - starts[-1]) if starts else None, labels
