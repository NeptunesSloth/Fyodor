import sys, time, re
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "rakdos"))
from common import *
from app.rules.layers import derive
from app.rules import characteristics as chars
ADRIX = "Adrix and Nev, Twincasters"
CMDS = [ADRIX, "Kenrith, the Returned King", "Najeela, the Blade-Blossom", "Golos, Tireless Pilgrim"]

def ctable(p1, players=2, adrix=True, **kw):
    spec = {"p1": dict(p1)}
    spec["p1"].setdefault("filler", "Island")
    spec["p1"].setdefault("filler_n", 30)
    t = T(spec, players=players, commanders=CMDS, **kw)
    if adrix:
        aid = [c.id for c in t.st.cards.values() if c.name == ADRIX and c.owner == "p1"][0]
        t.act("p1", type="move", card_ids=[aid], to={"zone": "battlefield", "player": "p1"})
        while t.decision() is not None: t.answer_default()
    return t

def ch(t, cid):
    c = t.st.cards[cid]; return derive(t.st, c, chars.of(c, cards), cards)

def bf(t, pid="p1"):
    """name -> total quantity (tokens may stack)"""
    out = {}
    for cid in t.zone(pid, "battlefield"):
        c = t.st.cards[cid]
        k = ch(t, cid).name + ("*" if c.is_token else "")
        out[k] = out.get(k, 0) + (c.quantity or 1)
    return out

def desc(t, cid):
    c = t.st.cards[cid]; x = ch(t, cid)
    return f"{x.name}[{c.name}] tok={c.is_token} q={c.quantity} types={getattr(x,'supertypes',None)} {getattr(x,'types',None)} {x.power}/{x.toughness} ctr={c.counters}"

def go(t, chooser=None, verbose=False, limit=2000):
    def c2(tt, d):
        if verbose: show(tt, "q")
        return chooser(tt, d) if chooser else None
    return t.resolve(c2, limit=limit)
