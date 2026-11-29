exec(open("route/clusters.py").read().split("\nimport math\nM=")[0])
import math
M=pcbnew.FromMM;V=lambda x,y:pcbnew.VECTOR2I(M(x),M(y));gnd=b.FindNet("GND")
groups=sorted(g.values(),key=len,reverse=True); main=set(k for k in groups[0] if k[0]!="i")
holes=[(T(t.GetPosition().x),T(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass()=="PCB_VIA"]
holes+=[(T(p.GetPosition().x),T(p.GetPosition().y)) for fp in b.GetFootprints() for p in fp.Pads() if p.GetDrillSize().x>0]
obst={L:[] for L in P}
for t in b.GetTracks():
    for L in P:
        if t.GetNetname()!="GND" and t.IsOnLayer(L): obst[L].append(t.GetEffectiveShape(L))
for fp in b.GetFootprints():
    for p in fp.Pads():
        for L in P:
            if p.GetNetname()!="GND" and p.IsOnLayer(L): obst[L].append(p.GetEffectiveShape(L))
    for L in P:  # footprint keepouts / cutouts
        pass
cut=[d.GetEffectiveShape() for d in b.GetDrawings() if d.GetLayer()==pcbnew.Edge_Cuts]
cut+=[g2.GetEffectiveShape() for fp in b.GetFootprints() for g2 in fp.GraphicalItems() if g2.GetLayer()==pcbnew.Edge_Cuts]
def inmain(L,x,y,r=0.55):
    pts=[(x,y)]+[(x+r*math.cos(a*math.pi/4),y+r*math.sin(a*math.pi/4)) for a in range(8)]
    for (L2,j) in main:
        if L2!=L: continue
        o=P[L].Outline(j)
        if all(o.PointInside(V(px,py)) and P[L].Contains(V(px,py)) for px,py in pts): return True
added=0
for grp in groups[1:]:
    pads=[items[k[1]] for k in grp if k[0]=="i"]
    best=None
    def search(it,L,other):
        px,py=T(it.GetPosition().x),T(it.GetPosition().y)
        for r in [0.6+0.1*k for k in range(55)]:
            for a in range(36):
                x,y=px+r*math.cos(a*math.pi/18),py+r*math.sin(a*math.pi/18)
                if any(math.hypot(x-hx,y-hy)<0.9 for hx,hy in holes): continue
                vs=pcbnew.SHAPE_CIRCLE(V(x,y),M(0.3))
                if any(sh.Collide(vs,M(0.2)) for LL in P for sh in obst[LL]) or any(sh.Collide(vs,M(0.35)) for sh in cut): continue
                seg=pcbnew.SHAPE_SEGMENT(V(px,py),V(x,y),M(0.25))
                if any(sh.Collide(seg,M(0.2)) for sh in obst[L]) or any(sh.Collide(seg,M(0.3)) for sh in cut): continue
                if inmain(other,x,y) or inmain(L,x,y): return (px,py,x,y,L)
    class Pt:
        def __init__(s,x,y,L): s.p=pcbnew.VECTOR2I(x,y); s.L=L
        def GetPosition(s): return s.p
        def IsOnLayer(s,L): return L in s.L
    starts=list(pads)
    for it in pads:
        if it.GetClass()=="PCB_TRACK": starts+= [Pt(it.GetStart().x,it.GetStart().y,[it.GetLayer()]),Pt(it.GetEnd().x,it.GetEnd().y,[it.GetLayer()])]
        if it.GetClass()=="PCB_VIA": starts.append(Pt(it.GetPosition().x,it.GetPosition().y,[pcbnew.F_Cu,pcbnew.B_Cu]))
    for it in starts:
        if hasattr(it,"GetClass") and it.GetClass()=="PCB_TRACK": continue
        for L,other in ((pcbnew.B_Cu,pcbnew.F_Cu),(pcbnew.F_Cu,pcbnew.B_Cu)):
            if it.IsOnLayer(L) and not best: best=search(it,L,other)
        if best: break
    print(len(grp),best)
    if best:
        px,py,x,y,L=best
        t=pcbnew.PCB_TRACK(b);t.SetStart(V(px,py));t.SetEnd(V(x,y));t.SetWidth(M(0.25));t.SetLayer(L);t.SetNet(gnd);b.Add(t)
        v=pcbnew.PCB_VIA(b);v.SetPosition(V(x,y));v.SetWidth(M(0.6));v.SetDrill(M(0.3));v.SetNet(gnd);b.Add(v);holes.append((x,y));added+=1
if added: pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save("tile.kicad_pcb"); print("saved",added)
