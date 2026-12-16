from lcommon import *
from app.rules import coverage
names = [l.split("\t")[2] for l in open("decklist.txt", encoding="utf-8").read().splitlines()]
for n in names:
    r = cards.resolve(n)
    if not r: print("MISSING", n); continue
    try:
        cv = coverage.of_card_data(cards.get(r["id"]))
        if cv.level != "FULL": print(cv.level, n, [f.label[:80] for f in cv.features if not f.supported])
    except Exception as e: print("ERR", n, e)
print("checked", len(names), coverage.of_card_data(cards.get(cards.resolve("Scute Swarm")["id"])).level)
