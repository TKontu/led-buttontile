import pcbnew, math
b=pcbnew.LoadBoard("tile.kicad_pcb"); M=pcbnew.FromMM; T=pcbnew.ToMM; V=lambda x,y:pcbnew.VECTOR2I(M(x),M(y))
BS=pcbnew.B_SilkS
def dot(x,y,r=0.18):
    s=pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_CIRCLE); s.SetFilled(True)
    s.SetCenter(V(x,y)); s.SetEnd(V(x+r,y)); s.SetLayer(BS); s.SetWidth(M(0.1)); b.Add(s)
def text(t,x,y,h=1.0,ang=0):
    s=pcbnew.PCB_TEXT(b); s.SetText(t); s.SetPosition(V(x,y)); s.SetLayer(BS); s.SetMirrored(True)
    s.SetTextSize(V(h,h)); s.SetTextThickness(M(0.15 if h<1.1 else 0.2)); s.SetTextAngleDegrees(ang); b.Add(s)
# 1) LED pin-1 (GND) dot just outside pad 1, on the outer side
n=0
for f in b.GetFootprints():
    if not f.GetReference().startswith("D"): continue
    p1=next(p for p in f.Pads() if p.GetNumber()=="1")
    cx,cy=T(f.GetPosition().x),T(f.GetPosition().y); px,py=T(p1.GetPosition().x),T(p1.GetPosition().y)
    ux=1 if px>cx else -1
    dot(px+ux*1.3, py); n+=1
# 2) J3 labels to the back
j3=b.FindFootprintByReference("J3")
for g in list(j3.GraphicalItems())+[j3.Reference()]:
    if g.GetLayer()==pcbnew.F_SilkS: g.SetLayer(BS); g.SetMirrored(True)
# 3) connector labels + pin-1 numbers
for ref,lab in (("J1","IN"),("J2","OUT")):
    f=b.FindFootprintByReference(ref); p1=next(p for p in f.Pads() if p.GetNumber()=="1")
    fx,fy=T(f.GetPosition().x),T(f.GetPosition().y); px,py=T(p1.GetPosition().x),T(p1.GetPosition().y)
    side=1 if py>fy else -1           # pads side
    text(lab, fx, fy-side*4.3, 1.2)
    text("1", px, py+side*1.9, 0.8)
# 4) orientation: top of the tile
text("TOP ^", 145.0, 102.2, 1.0)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save("tile.kicad_pcb"); print("led dots",n)
