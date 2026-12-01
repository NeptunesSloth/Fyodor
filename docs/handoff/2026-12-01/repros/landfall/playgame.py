"""'elem' (from the user's app.sqlite, read-only) mirror, soak.Game bots, N turns. usage: playgame.py TURNS SEED"""
import sqlite3, threading, time, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "lib"))
from combo_lib import repo, cards
from app.decks.repository import DeckRepository
from app.decks import service as deck_service
from app.game.factory import DeckCard
from tools import soak
conn = sqlite3.connect("file:C:/Users/littl/Fyodor/data/app.sqlite?mode=ro", uri=True, check_same_thread=False); conn.row_factory = sqlite3.Row
deck = [d for d in DeckRepository(conn, threading.RLock()).list_all() if d.id == "af3a90471a0a42279d4cb9fb48ccb947"][0]
entries, _ = deck_service.reconcile_entries(deck.entries, repo)
names = repo.get_many([e.printing_id for e in entries if e.printing_id])
g = [DeckCard(e.section, e.quantity, names[e.printing_id]["name"] if e.printing_id in names else e.name, e.printing_id if e.printing_id in names else None) for e in entries]
print("deck", deck.name, sum(x.quantity for x in g), "cards")
turns, seed = int(sys.argv[1]), int(sys.argv[2])
report, privacy = soak.Report(), soak.Privacy(cards)
t = time.perf_counter()
soak.Game(cards, [g, g], seed, 2, report, privacy, names=["elem", "elem2"]).play(turns)
print(f"{time.perf_counter()-t:.1f}s outcomes {dict(report.outcomes)} problems {len(report.problems)}")
print(report.text()[:3000])
