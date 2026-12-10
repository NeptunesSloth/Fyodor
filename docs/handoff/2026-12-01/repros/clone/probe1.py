from ccommon import *
# Rite of Replication kicked on a vanilla creature with Adrix: 5 -> 10 tokens
t = ctable({"battlefield": [(12, "Island"), "Biovisionary"], "hand": ["Rite of Replication"]})
t.mana(U=10, G=1)
t.cast("Rite of Replication", kicked=True) if False else None
print(t.abilities(t.id("Biovisionary")))
print([ (k,) for k in t.view()["rules"].keys()])
