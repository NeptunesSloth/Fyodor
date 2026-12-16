import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "lib"))
from combo_lib import cards
names=[l.split("\t")[2] for l in open(sys.argv[1],encoding="utf-8") if l.startswith(("main","commander"))]
for n in names:
    if n in ("Island","Forest"): continue
    r = cards.resolve(n)
    if not r: print("MISSING", n); continue
    print("==", r["name"], "|", r.get("mana_cost"), "|", r.get("type_line"))
    print(r.get("oracle_text"))
