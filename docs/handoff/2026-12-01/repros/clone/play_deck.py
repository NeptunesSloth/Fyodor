"""Does 'super clons' load and play: 2 soak games (bot), super clons vs itself x2 + 2 other commanders' piles, 8 turns."""
import os, sys, time, json, traceback
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "lib"))
from combo_lib import cards
from app.game.factory import DeckCard
from tools import soak
deck = []
for l in open("decklist.txt", encoding="utf-8"):
    sec, q, n, *_ = l.rstrip("\n").split("\t")
    if sec not in ("main", "commander"): continue
    r = cards.resolve(n)
    if not r: print("MISSING", n); continue
    deck.append(DeckCard(sec, int(q), r["name"], r["id"]))
print("cards", sum(d.quantity for d in deck))
for seed in (11, 12):
    report, privacy = soak.Report(), soak.Privacy(cards)
    g = soak.Game(cards, [deck, deck], seed, 2, report, privacy, names=["clons A", "clons B"])
    a = time.perf_counter()
    try:
        g.play(10)
    except Exception:
        traceback.print_exc()
    st = g.session.state
    print(f"seed {seed}: {time.perf_counter()-a:.1f}s turn {st.turn.number} winner {st.rules.winner} life", {p: st.players[p].life for p in st.seat_order})
    print(report.text()[:2500])
