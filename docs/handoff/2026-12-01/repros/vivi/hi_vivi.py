"""Vivi's mana prompt at high power (after a Reiterate loop) + answerers (clock/dummy/bot); Vivi at 0 power activation."""
from vcommon import *
from pathlib import Path
from combo_lib import check_answerers, Rec
t = vtable({"battlefield": [(5, "Island"), (5, "Mountain")], "hand": ["Opt"]})
try: t.activate(VIVI, "Add X"); print("Vivi at power 0: activation accepted, pool", poolsum(t), "decision", t.decision() and t.decision().prompt)
except Exception as e: print("Vivi at power 0 REFUSED:", str(e)[:200])
t = vtable({"battlefield": [(5, "Island"), (5, "Mountain"), "Ruby Medallion", "Helm of Awakening"], "hand": ["Seething Song", "Reiterate"]}, life=1000)
t.act("p1", type="set_prefs", hold_priority=True)
t.cast("Seething Song"); ss = t.ids("Seething Song", "p1", "stack")[0]
settle_to(t, lambda t: t.zone(None, "stack") == [ss])
t.act("p1", type="set_prefs", hold_priority=False)
t.act("p1", type="cast_spell", card_id=t.id("Reiterate", "p1", "hand"), buyback=True, targets=[ss]); settle_to(t, lambda t: t.zone(None, "stack") == [ss])
rec = t.st.rules.recent["p1"]; k = next(i for i in range(1, len(rec)+1) if rec[-i]["type"] == "cast_spell")
t.act("p1", type="repeat_sequence", count=k, times=40)
print("vivi counters", vivi(t).counters)
a = time.perf_counter(); t.activate(VIVI, "Add X"); d = t.decision()
print(f"activate {time.perf_counter()-a:.2f}s; decision", d and (d.kind, d.prompt, d.min_choices, d.max_choices, len(d.options), [o.label for o in d.options][:4], [o.label for o in d.options][-2:]))
r = Rec("vivi mana hi", [], out=Path(str(__import__("pathlib").Path(__file__).resolve().parents[1] / "vivi" / "answerers.jsonl")))
check_answerers(t, r, "vivi mana X=42")
t.answer_default(); print("pool after", pool(t))
