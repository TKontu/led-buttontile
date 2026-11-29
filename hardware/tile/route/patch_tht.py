import pcbnew, math
b=pcbnew.LoadBoard("tile/tile.kicad_pcb"); M=pcbnew.FromMM; T=pcbnew.ToMM
old=b.FindFootprintByReference("J3")
nets={p.GetNumber():p.GetNet() for p in old.Pads()}
fp=pcbnew.FootprintLoad("lib/moodboard.pretty","PowerInject_THT")
print("loaded",fp is not None)
fp.SetReference("J3"); fp.SetValue("5V_INJECT")
fp.SetPath(old.GetPath())
b.Delete(old); b.Add(fp)
fp.SetPosition(pcbnew.VECTOR2I(M(128.545),M(146.545)))
fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
for p in fp.Pads(): p.SetNet(nets[p.GetNumber()])
for ang in (-45,45,135,-135):
    fp.SetOrientationDegrees(ang)
    P={p.GetNumber():(T(p.GetPosition().x),T(p.GetPosition().y)) for p in fp.Pads()}
    if math.hypot(P["1"][0]-126.75,P["1"][1]-144.75)<0.05: break
print("J3",ang,P, b.GetLayerName(fp.GetLayer()))
for r in ("J1","J2"):
    f=b.FindFootprintByReference(r)
    f.SetDNP(False); f.SetExcludedFromBOM(False); f.SetExcludedFromPosFiles(False)
    f.SetField("LCSC","C265111"); f.GetFieldByName("LCSC").SetVisible(False)
for f in b.GetFootprints():
    if f.GetReference().startswith("D"): f.SetValue("SK6812MINI-E")
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save("tile/tile.kicad_pcb"); print("saved")
