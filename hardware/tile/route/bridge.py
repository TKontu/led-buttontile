import pcbnew,math,sys
b=pcbnew.LoadBoard("tile.kicad_pcb");M=pcbnew.FromMM;T=pcbnew.ToMM;V=lambda x,y:pcbnew.VECTOR2I(M(x),M(y))
gnd=b.FindNet("GND")
zs={z.GetLayer():z.GetFilledPolysList(z.GetLayer()) for z in b.Zones()}
def island(P,x,y):
    for i in range(P.OutlineCount()):
        if P.Outline(i).PointInside(V(x,y)) and P.Contains(V(x,y)): return i
L=pcbnew.F_Cu;P=zs[L]
obst=[]
for t in b.GetTracks():
    if t.GetNetname()!="GND" and t.IsOnLayer(L): obst.append(t.GetEffectiveShape(L))
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname()!="GND" and p.IsOnLayer(L): obst.append(p.GetEffectiveShape(L))
    for z in f.Zones(): pass
cut=[]
for d in b.GetDrawings():
    if d.GetLayer()==pcbnew.Edge_Cuts: cut.append(d.GetEffectiveShape())
for f in b.GetFootprints():
    for g in f.GraphicalItems():
        if g.GetLayer()==pcbnew.Edge_Cuts: cut.append(g.GetEffectiveShape())
src=(69,70); best=None
for i in src:
    o=P.Outline(i); A=[(T(o.CPoint(k).x),T(o.CPoint(k).y)) for k in range(o.PointCount())]
    for j in range(P.OutlineCount()):
        if j in src or P.Outline(j).Area()/1e12<50: continue
        oj=P.Outline(j); Bp=[(T(oj.CPoint(k).x),T(oj.CPoint(k).y)) for k in range(oj.PointCount())]
        for a in A[::1]:
            for c in Bp:
                d=math.hypot(a[0]-c[0],a[1]-c[1])
                if d>3 or (best and d>=best[0]): continue
                # extend 0.2 mm into both islands
                ux,uy=(c[0]-a[0])/d,(c[1]-a[1])/d
                s=(a[0]-0.2*ux,a[1]-0.2*uy); e=(c[0]+0.2*ux,c[1]+0.2*uy)
                seg=pcbnew.SHAPE_SEGMENT(V(*s),V(*e),M(0.25))
                if any(sh.Collide(seg,M(0.2)) for sh in obst): continue
                if any(sh.Collide(seg,M(0.3)) for sh in cut): continue
                best=(d,s,e,i,j)
print(best)
if best and "--apply" in sys.argv:
    t=pcbnew.PCB_TRACK(b);t.SetStart(V(*best[1]));t.SetEnd(V(*best[2]));t.SetWidth(M(0.25));t.SetLayer(L);t.SetNet(gnd);b.Add(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save("tile.kicad_pcb"); print("applied")
