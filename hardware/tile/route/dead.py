exec(open("route/clusters.py").read().split("\nimport math\nM=")[0])
groups=sorted(g.values(),key=len,reverse=True); n=0
for grp in groups[1:]:
    its=[items[k[1]] for k in grp if k[0]=="i"]
    if any(i.GetClass()=="PAD" for i in its): print("has pads, skip"); continue
    for i in its: print("del",i.GetClass(),round(T(i.GetPosition().x),2),round(T(i.GetPosition().y),2)); b.Delete(i); n+=1
if n: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save("tile.kicad_pcb")
