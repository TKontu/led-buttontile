exec(open("route/clusters.py").read().split("\nimport math\nM=")[0])
grp=sorted(g.values(),key=len,reverse=True)[1]
for k in grp:
    if k[0]=="i":
        i=items[k[1]]; print(i.GetClass(), i.GetParentFootprint().GetReference()+":"+i.GetNumber() if i.GetClass()=="PAD" else "", [round(T(v),2) for v in ((i.GetStart().x,i.GetStart().y,i.GetEnd().x,i.GetEnd().y) if i.GetClass()=="PCB_TRACK" else (i.GetPosition().x,i.GetPosition().y))])
