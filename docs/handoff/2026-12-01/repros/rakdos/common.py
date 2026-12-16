import sys, time, re, json
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "lib"))
from combo_lib import T, cards, rules, timed, try_repeat, tokens, objects, CATCH
from app.game.control import decider_of
KUJA = "Kuja, Genome Sorcerer"
CMDS = [KUJA, "Kenrith, the Returned King", "Najeela, the Blade-Blossom", "Golos, Tireless Pilgrim"]

def table(p1, players=4, **kw):
    spec = {"p1": dict(p1)}
    spec["p1"].setdefault("filler", "Mountain")
    spec["p1"].setdefault("filler_n", 30)
    return T(spec, players=players, commanders=CMDS, **kw)

def show(t, tag=""):
    d = t.decision()
    if d is None:
        print(f"  [{tag}] no decision; priority {t.st.rules.priority}; stack", [t.st.cards[c].name for c in t.zone(None, 'stack')])
        return None
    print(f"  [{tag}] DECISION {d.kind} by {decider_of(t.st, d)} min{d.min_choices} max{d.max_choices}: {(d.prompt or '')[:220]!r}")
    for o in d.options[:12]:
        nm = t.st.cards[o.card_id].name if o.card_id and o.card_id in t.st.cards else ""
        print(f"      - {o.id} | {o.label!r} {nm}")
    return d

def pick(t, d, pat):
    for o in d.options:
        nm = t.st.cards[o.card_id].name if o.card_id and o.card_id in t.st.cards else ""
        if re.search(pat, (o.label or "") + " " + nm + " " + o.id, re.I):
            return {"type": "choose", "decision_id": d.id, "option_ids": [o.id]}
    return None

def stack(t):
    return [t.st.cards[c].name for c in t.zone(None, 'stack')]

def pool(t, pid="p1"):
    p = t.st.players[pid]
    return dict(p.mana), len(p.mana_units)

def poolsum(t, pid="p1"):
    p = t.st.players[pid]
    return sum(p.mana.values()) + len(p.mana_units)

def hint_cards(t, pid="p1"):
    out = []
    for h in t.hints(pid):
        if isinstance(h, dict):
            cid = h.get("card_id")
            out.append((t.st.cards[cid].name if cid in t.st.cards else cid, h.get("type") or h.get("kind")))
    return out

def lives(t):
    return {p: t.life(p) for p in t.st.seat_order}

def errs():
    x = list(CATCH.records); del CATCH.records[:]; return x
