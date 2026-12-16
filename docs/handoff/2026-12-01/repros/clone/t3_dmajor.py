from ccommon import *
t = ctable({"battlefield": [(12, "Island"), "Helm of the Host"], "hand": ["Double Major", "Biovisionary"]}, adrix=False)
t.mana(U=6, G=3)
t.act("p1", type="set_prefs", hold_priority=True)
aid = t.id(ADRIX, "p1")
t.act("p1", type="cast_spell", card_id=aid)
print("stack", stack(t), t.zone(None,"stack"), aid, t.st.cards[aid].zone)
try:
    t.act("p1", type="cast_spell", card_id=t.id("Double Major"), targets=[t.zone(None,"stack")[-1]])
except Exception as e: print("ERR target", e)
if len(stack(t))<2:
    t.act("p1", type="cast_spell", card_id=t.id("Double Major"))
    show(t, "dm")
go(t, verbose=True)
for c in t.zone("p1","battlefield"):
    if ch(t,c).name==ADRIX: print("  ", desc(t,c))
print("bf: expect Adrix + 1 nonlegendary Adrix* token (707.10, copy of spell becomes token, not 'created' so no doubling 111.1)", bf(t))
# Helm haste check
t.activate("Helm of the Host", "Equip", targets=[t.id(ADRIX,"p1","battlefield")])
go(t)
for _ in range(10):
    if t.st.turn.phase not in ("main1",): break
    if t.decision(): break
    t.act(t.st.rules.priority, type="pass_priority")
go(t, rules(("attack", lambda tt,d: {"type":"choose","decision_id":d.id,"option_ids":[]})))
for c in t.zone("p1","battlefield"):
    if ch(t,c).name==ADRIX: print("  ", desc(t,c), [a[2] for a in t.abilities(c)][:4], "sick", getattr(t.st.cards[c],'summoning_sick',None))
v = t.view("p1")
print("bf", bf(t))
