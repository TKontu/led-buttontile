import pcbnew, math, itertools
b=pcbnew.LoadBoard("tile/tile.kicad_pcb");M=pcbnew.FromMM;T=pcbnew.ToMM;V=lambda x,y:pcbnew.VECTOR2I(M(x),M(y))
Ls=[pcbnew.F_Cu,pcbnew.B_Cu]; J3=b.FindFootprintByReference("J3")
OD,DR,CL=2.5,1.3,0.25
def shapes(netok):
    out={L:[] for L in Ls}
    for t in b.GetTracks():
        for L in Ls:
            if t.IsOnLayer(L) and t.GetNetname() not in netok: out[L].append(t.GetEffectiveShape(L))
    for f in b.GetFootprints():
        if f is J3: continue
        for p in f.Pads():
            for L in Ls:
                if p.IsOnLayer(L) and p.GetNetname() not in netok: out[L].append(p.GetEffectiveShape(L))
    return out
obs={"+5V":shapes({"+5V"}),"GND":shapes({"GND"})}
cut=[d.GetEffectiveShape() for d in b.GetDrawings() if d.GetLayer()==pcbnew.Edge_Cuts]
cut+=[g.GetEffectiveShape() for f in b.GetFootprints() for g in f.GraphicalItems() if g.GetLayer()==pcbnew.Edge_Cuts]
holes=[(T(t.GetPosition().x),T(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass()=="PCB_VIA"]
holes+=[(T(p.GetPosition().x),T(p.GetPosition().y)) for f in b.GetFootprints() for p in f.Pads() if p.GetDrillSize().x>0]
p5=[t.GetEffectiveShape(pcbnew.B_Cu) for t in b.GetTracks() if t.GetNetname()=="+5V" and t.IsOnLayer(pcbnew.B_Cu) and t.GetClass()=="PCB_TRACK"]
def clear(x,y,net):
    if not (101.0<=x<=189.0 and 101.0<=y<=219.0): return False
    c=pcbnew.SHAPE_CIRCLE(V(x,y),M(OD/2))
    if any(s.Collide(c,M(CL)) for L in Ls for s in obs[net][L]): return False
    if any(s.Collide(c,M(0.5)) for s in cut): return False
    # stitching vias of GND are fine for the GND pad only if not overlapping the drill
    return all(math.hypot(x-hx,y-hy)>DR/2+0.3+0.5 for hx,hy in holes)
res=[]
x=102.0
while x<188.1:
    y=102.0
    while y<218:
        if clear(x,y,"+5V"):
            c=pcbnew.SHAPE_CIRCLE(V(x,y),M(OD/2)); on5=any(s.Collide(c,0) for s in p5)
            for ang in range(0,360,45):
                for pitch in (5.08,):
                    gx,gy=x+pitch*math.cos(math.radians(ang)),y+pitch*math.sin(math.radians(ang))
                    if clear(gx,gy,"GND"): res.append((not on5,round(x,2),round(y,2),round(gx,2),round(gy,2)))
        y+=0.25
    x+=0.25
res.sort(); print(len(res))
on=[r for r in res if not r[0]]; print("on +5V copper:",len(on))
seen=set()
for r in res:
    k=(round(r[1]),round(r[2]))
    if k in seen: continue
    seen.add(k); print(r)
    if len(seen)>25: break
