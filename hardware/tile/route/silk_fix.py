import pcbnew, math
b=pcbnew.LoadBoard("tile.kicad_pcb"); M=pcbnew.FromMM; T=pcbnew.ToMM; V=lambda x,y:pcbnew.VECTOR2I(M(x),M(y))
BS=pcbnew.B_SilkS
opens=[p.GetEffectiveShape(pcbnew.B_Cu) for f in b.GetFootprints() for p in f.Pads() if p.IsOnLayer(pcbnew.B_Mask)]
opens+=[t.GetEffectiveShape(pcbnew.B_Cu) for t in b.GetTracks() if t.GetClass()=="PCB_VIA"]
silk=[]
for f in b.GetFootprints():
    for g in f.GraphicalItems():
        if g.GetLayer()==BS: silk.append(g.GetEffectiveShape())
def ok(x,y,r=0.18):
    c=pcbnew.SHAPE_CIRCLE(V(x,y),M(r))
    return not any(s.Collide(c,M(0.2)) for s in opens) and not any(s.Collide(c,M(0.15)) for s in silk)
moved=0
dots=[d for d in b.GetDrawings() if d.GetLayer()==BS and d.GetClass()=="PCB_SHAPE" and d.GetShape()==pcbnew.SHAPE_T_CIRCLE]
for d in dots:
    x,y=T(d.GetCenter().x),T(d.GetCenter().y)
    if ok(x,y): continue
    # nearest LED pad 1
    f=min((f for f in b.GetFootprints() if f.GetReference().startswith("D")),key=lambda f:math.hypot(T(f.GetPosition().x)-x,T(f.GetPosition().y)-y))
    p1=next(p for p in f.Pads() if p.GetNumber()=="1"); px,py=T(p1.GetPosition().x),T(p1.GetPosition().y)
    cy=T(f.GetPosition().y); uy=1 if py>cy else -1; cx=T(f.GetPosition().x); ux=1 if px>cx else -1
    for dx,dy in [(0,uy*0.85),(ux*0.6,uy*0.85),(ux*1.3,uy*0.6),(ux*1.6,0),(-ux*0.6,uy*0.85),(ux*1.3,-uy*0.5)]:
        if ok(px+dx,py+dy):
            d.SetCenter(V(px+dx,py+dy)); d.SetEnd(V(px+dx+0.18,py+dy)); moved+=1; break
    else: print("no spot for",f.GetReference())
print("dots moved",moved)
# chip reference fields: put them on the far side of the body
for r,dy in (("U1",-2.6),("U2",-2.8)):
    f=b.FindFootprintByReference(r); f.Reference().SetPosition(V(T(f.GetPosition().x),T(f.GetPosition().y)+dy))
for d in b.GetDrawings():
    if d.GetClass()=="PCB_TEXT" and d.GetText().startswith("MOOD BOARD"):
        d.SetPosition(V(145.0,192.6))
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save("tile.kicad_pcb")
