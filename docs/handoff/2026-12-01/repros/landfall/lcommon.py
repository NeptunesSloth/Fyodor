import sys, os, re, time
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "rakdos"))
from common import *
from common import table as _t
OM = "Omnath, Locus of Creation"
LCMDS = [OM, "Kenrith, the Returned King", "Najeela, the Blade-Blossom", "Golos, Tireless Pilgrim"]

def ltable(p1, players=4, omnath=True, **kw):
    spec = {"p1": dict(p1)}
    spec["p1"].setdefault("filler", "Forest")
    spec["p1"].setdefault("filler_n", 30)
    t = T(spec, players=players, commanders=LCMDS, **kw)
    if omnath:
        oid = [c.id for c in t.st.cards.values() if c.name == OM and c.owner == "p1"][0]
        t.act("p1", type="move", card_ids=[oid], to={"zone": "battlefield", "player": "p1"})
        while t.decision() is not None: t.answer_default()
    return t

def settle(t, chooser=None, verbose=False, limit=2000):
    g = 0
    while g < limit:
        g += 1
        d = t.decision()
        if d is not None:
            if verbose: show(t, "settle")
            p = chooser(t, d) if chooser else None
            if p is None: t.answer_default(d)
            else: t.s.perform(decider_of(t.st, d), p)
            continue
        if not t.zone(None, "stack"): return g
        t.act(t.st.rules.priority, type="pass_priority")
    raise AssertionError("settle limit")

def play_land(t, name, pid="p1"):
    cid = name if name in t.st.cards else t.id(name, pid, "hand")
    t.act(pid, type="play_land", card_id=cid)
    return cid

def bf(t, pid="p1"):
    return t.names(pid, "battlefield")

def poolsum(t, pid="p1"):
    p = t.st.players[pid]
    return sum(p.mana.values()) + len(p.mana_units)
