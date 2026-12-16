"""Repeat with count=1 when the last action was 'Pass priority': it replays passes and walks the player out of their own main phase
(through combat and end step into the next player's turn), losing the Seething Song mana. Also: Repeat that wins the game rolls the winning iteration back
(see wizard_storm.py 40)."""
from common import *
t = table({"battlefield": [(9, "Mountain")], "hand": ["Seething Song", "Reiterate"]}, players=4)
t.act("p1", type="set_prefs", hold_priority=True)
t.cast("Seething Song")
t.act("p1", type="pass_priority")
print("turn", t.st.turn.number, t.st.turn.phase, "pool", poolsum(t), "repeatable", t.view()["rules"]["repeatable"][-2:])
t.act("p1", type="repeat_sequence", count=1, times=100)
print("after Repeat(count 1) x100: turn", t.st.turn.number, t.st.turn.active_player, t.st.turn.phase, "pool", poolsum(t), "log", t.log_tail(1))
