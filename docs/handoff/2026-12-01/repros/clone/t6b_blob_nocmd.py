"""Biowaste Blob with the commander NOT on the battlefield: 'if you control a commander' (603.4 intervening if) -> no copy."""
from ccommon import *
t = ctable({"battlefield": [(8, "Island"), "Biowaste Blob"]}, adrix=False)
def blobs(): return sum((t.st.cards[c].quantity or 1) for c in t.zone("p1", "battlefield") if ch(t, c).name == "Biowaste Blob")
print("after setup (passed p1 turn-1 upkeep, Adrix in command zone):", t.st.turn.number, t.st.turn.phase, "blobs", blobs(), "expect 1")
print(" commander zone", t.names("p1", "command"), "log", [l for l in t.log_tail(30) if "Blob" in l][:5])
