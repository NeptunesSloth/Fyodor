import sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1] / "lib"))
from combo_lib import cards
for n in sys.argv[1:]:
    r = cards.resolve(n)
    if not r: print("MISSING", n); continue
    print("==", r["name"], "|", r.get("mana_cost"), "|", r.get("type_line"))
    print(r.get("oracle_text"))
    for f in r.get("card_faces") or []:
        print("  face:", f.get("name"), f.get("mana_cost"), f.get("type_line")); print("  ", f.get("oracle_text"))
