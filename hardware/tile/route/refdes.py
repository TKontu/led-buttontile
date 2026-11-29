# Show every back-side reference designator (0.8 mm), each moved to the nearest spot clear of pads, bodies, holes and silk.
import pcbnew, itertools, math
B = pcbnew.LoadBoard('tile.kicad_pcb'); M = pcbnew.FromMM
SILK = B.GetLayerID('B.Silkscreen'); BCU = B.GetLayerID('B.Cu'); H, T = 0.8, 0.15
def bb(o, inf=0.0):
    r = o.GetBoundingBox(); r.Inflate(M(inf)); return r
obst = []
fps = [f for f in B.GetFootprints() if f.GetLayer() == BCU]
for f in B.GetFootprints():
    for p in f.Pads():
        if p.IsOnLayer(BCU) or p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH): obst.append(bb(p, 0.2))
    if f.GetLayer() == BCU and f.GetReference()[0] in 'UJCRD': obst.append(f.GetBoundingBox(False))
    for g in f.GraphicalItems():
        if g.GetLayer() == SILK: obst.append(bb(g, 0.15))
    if f.Value().IsVisible() and f.Value().GetLayer() == SILK: obst.append(bb(f.Value(), 0.15))
    R = f.Reference()
    if R.IsVisible() and R.GetLayer() == SILK and f.GetReference()[0] == 'J': obst.append(bb(R, 0.15))
for d in B.GetDrawings():
    if d.GetLayer() in (SILK, B.GetLayerID('Edge.Cuts')): obst.append(bb(d, 0.25))
edge = B.GetBoardEdgesBoundingBox(); edge.Inflate(M(-0.5))
todo = [f for f in fps if f.GetReference()[0] in 'CRDU']
todo.sort(key=lambda f: (f.GetReference()[0] != 'U', f.GetReference()))
for f in todo:
    R = f.Reference(); R.SetVisible(True); R.SetLayer(SILK); R.SetMirrored(True)
    R.SetTextSize(pcbnew.VECTOR2I(M(H), M(H))); R.SetTextThickness(M(T)); R.SetTextAngleDegrees(0)
    K = 32 if f.GetReference()[0] == 'U' else 14
    c = f.GetBoundingBox(False).GetCenter(); cx, cy = c.x, c.y
    near = [o for o in obst if abs(o.GetCenter().x - cx) < M(10) and abs(o.GetCenter().y - cy) < M(10)]
    best = None
    for dx, dy in sorted(itertools.product([i*0.25 for i in range(-K, K+1)], repeat=2), key=lambda d: d[0]**2 + d[1]**2):
        R.SetPosition(pcbnew.VECTOR2I(cx + M(dx), cy + M(dy))); r = bb(R)
        if edge.Contains(r.GetOrigin()) and edge.Contains(r.GetEnd()) and not any(r.Intersects(o) for o in near):
            best = (dx, dy); break
    if best is None: print('NO SPOT', f.GetReference()); R.SetVisible(False); continue
    obst.append(bb(R, 0.15))
B.Save('tile.kicad_pcb'); print('placed', len(todo))
