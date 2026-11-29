import pcbnew
b=pcbnew.LoadBoard("tile.kicad_pcb");T=pcbnew.ToMM
P={L:next(z for z in b.Zones() if z.GetLayer()==L).GetFilledPolysList(L) for L in (pcbnew.F_Cu,pcbnew.B_Cu)}
par={}
def f(a):
    par.setdefault(a,a)
    while par[a]!=a: par[a]=par[par[a]]; a=par[a]
    return a
def u(a,c): par[f(a)]=f(c)
items=[t for t in b.GetTracks() if t.GetNetname()=="GND"]+[p for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetname()=="GND"]
for L in P:
    for i in range(P[L].OutlineCount()): f((L,i))
for n,it in enumerate(items):
    f(("i",n))
    for L in P:
        if not it.IsOnLayer(L): continue
        sh=it.GetEffectiveShape(L)
        for i in range(P[L].OutlineCount()):
            o=P[L].Outline(i)
            if o.BBox().Intersects(sh.BBox()) and sh.Collide(pcbnew.SHAPE_POLY_SET(o) if False else o,0): u(("i",n),(L,i))
# items touching each other
for a in range(len(items)):
    for c in range(a+1,len(items)):
        A,B=items[a],items[c]
        for L in P:
            if A.IsOnLayer(L) and B.IsOnLayer(L) and A.GetEffectiveShape(L).Collide(B.GetEffectiveShape(L),0): u(("i",a),("i",c))
from collections import defaultdict
g=defaultdict(list)
for k in list(par): g[f(k)].append(k)
for r,ks in sorted(g.items(),key=lambda x:-len(x[1]))[:8]:
    isl=[k for k in ks if k[0]!="i"]; its=[items[k[1]] for k in ks if k[0]=="i"]
    bb=[P[L].Outline(i).BBox() for L,i in isl]
    print(len(ks),"islands",len(isl),"items",len(its), [(round(T(x.GetLeft()),1),round(T(x.GetTop()),1),round(T(x.GetRight()),1),round(T(x.GetBottom()),1)) for x in bb][:3],
      [(it.GetParentFootprint().GetReference() if it.GetClass()=="PAD" else it.GetClass()) for it in its][:4])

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
cut=[d.GetEffectiveShape() for d in b.GetDrawings() if d.GetLayer()==pcbnew.Edge_Cuts]
cut+=[g2.GetEffectiveShape() for fp in b.GetFootprints() for g2 in fp.GraphicalItems() if g2.GetLayer()==pcbnew.Edge_Cuts]
def inside(L,i,x,y,r):
    o=P[L].Outline(i)
    return all(o.PointInside(V(x+r*math.cos(a*math.pi/4)*(k>0),y+r*math.sin(a*math.pi/4)*(k>0))) and P[L].Contains(V(x+r*math.cos(a*math.pi/4)*(k>0),y+r*math.sin(a*math.pi/4)*(k>0))) for k in (0,1) for a in range(8))
fixed=0
for grp in groups[1:]:
    isl=[k for k in grp if k[0]!="i"]; done=None
    # 1) via
    for (L,i) in isl:
        bb=P[L].Outline(i).BBox(); other=pcbnew.B_Cu if L==pcbnew.F_Cu else pcbnew.F_Cu
        x=T(bb.GetLeft())
        while x<T(bb.GetRight()) and not done:
            y=T(bb.GetTop())
            while y<T(bb.GetBottom()) and not done:
                if all(math.hypot(x-hx,y-hy)>1.0 for hx,hy in holes) and inside(L,i,x,y,0.5):
                    for (L2,j) in main:
                        if L2==other and P[L2].Outline(j).BBox().Contains(V(x,y)) and inside(L2,j,x,y,0.5):
                            done=("via",x,y); break
                y+=0.1
            x+=0.1
        if done: break
    # 2) short bridge track
    if not done:
        best=None
        for (L,i) in isl:
            o=P[L].Outline(i); A=[(T(o.CPoint(k).x),T(o.CPoint(k).y)) for k in range(o.PointCount())]
            for (L2,j) in main:
                if L2!=L: continue
                oj=P[L].Outline(j)
                if not oj.BBox().Inflate(M(3)).Intersects(o.BBox()): continue
                Bp=[(T(oj.CPoint(k).x),T(oj.CPoint(k).y)) for k in range(oj.PointCount())]
                for a in A:
                    for c in Bp:
                        d=math.hypot(a[0]-c[0],a[1]-c[1])
                        if d<0.05 or d>3 or (best and d>=best[0]): continue
                        ux,uy=(c[0]-a[0])/d,(c[1]-a[1])/d
                        s=(a[0]-0.2*ux,a[1]-0.2*uy); e=(c[0]+0.2*ux,c[1]+0.2*uy)
                        seg=pcbnew.SHAPE_SEGMENT(V(*s),V(*e),M(0.25))
                        if any(sh.Collide(seg,M(0.2)) for sh in obst[L]) or any(sh.Collide(seg,M(0.3)) for sh in cut): continue
                        best=(d,s,e,L)
        if best: done=("trk",)+best
    print(len(grp),done)
    if not done: continue
    fixed+=1
    if done[0]=="via":
        v=pcbnew.PCB_VIA(b);v.SetPosition(V(done[1],done[2]));v.SetWidth(M(0.6));v.SetDrill(M(0.3));v.SetNet(gnd);b.Add(v);holes.append(done[1:3])
    else:
        t=pcbnew.PCB_TRACK(b);t.SetStart(V(*done[2]));t.SetEnd(V(*done[3]));t.SetWidth(M(0.25));t.SetLayer(done[4]);t.SetNet(gnd);b.Add(t)
if fixed:
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save("tile.kicad_pcb"); print("saved",fixed)
