#!/usr/bin/env python3
"""Post-route clean-up for the tile (run by route_tile_pcb.py, or on its own).

1. Remove zero-length track stubs.
2. Widen tracks thinner than 0.15 mm (Freerouting neck-downs) where clearance allows.
3. GND escapes: for every GND pad the DRC still reports unconnected, add a short track
   on the pad's layer to a via that lands inside the other side's GND pour, after a
   real collision check against all other-net copper on that layer.
4. Refill the pours and save.
"""
import math, os, re, subprocess
import pcbnew

HW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(HW, "tile", "tile.kicad_pcb")
RPT = os.path.join(HW, "tile", "route", "fix_drc.rpt")
MM, mm = pcbnew.FromMM, pcbnew.ToMM
CLR = 0.2          # mm, a little above the 0.18 mm net-class clearance

board = pcbnew.LoadBoard(PCB)
gnd = board.FindNet("GND")

def V(x, y): return pcbnew.VECTOR2I(MM(x), MM(y))

# 1 + 2 ------------------------------------------------------------------------
removed = widened = 0
tracks = [t for t in board.GetTracks() if t.GetClass() == "PCB_TRACK"]
for t in tracks:
    if t.GetStart() != t.GetEnd() and t.GetWidth() < MM(0.15):
        t.SetWidth(MM(0.15)); widened += 1
for t in [t for t in tracks if t.GetStart() == t.GetEnd()]:
    board.Delete(t); removed += 1
print(f"stubs removed: {removed}, tracks widened to 0.15 mm: {widened}")

# 3 ----------------------------------------------------------------------------
def other_copper(layer, net):
    items = []
    for t in board.GetTracks():
        if t.GetNetCode() != net and t.IsOnLayer(layer): items.append(t)
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetCode() != net and (p.IsOnLayer(layer) or p.GetDrillSize().x > 0): items.append(p)
    return items

def clear(shape, items, layer):
    return not any(it.GetEffectiveShape(layer).Collide(shape, MM(CLR)) for it in items)

def edge_ok(x, y, r):
    """Stay 0.3 mm off every Edge.Cuts shape (board outline and LED cutouts)."""
    p = V(x, y)
    for d in board.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts and d.GetEffectiveShape().Collide(p, MM(r + 0.3)):
            return False
    for fp in board.GetFootprints():
        for g in fp.GraphicalItems():
            if g.GetLayer() == pcbnew.Edge_Cuts and g.GetEffectiveShape().Collide(p, MM(r + 0.3)):
                return False
    return True

def path_ok(pts, items, layer, w):
    for a_, b_ in zip(pts, pts[1:]):
        if not clear(pcbnew.SHAPE_SEGMENT(a_, b_, MM(w)), items, layer): return False
        for i in range(11):
            x = mm(a_.x) + (mm(b_.x) - mm(a_.x)) * i / 10; y = mm(a_.y) + (mm(b_.y) - mm(a_.y)) * i / 10
            if not edge_ok(x, y, w / 2): return False
    return True

def drc_partner(ref, num):
    """Position of the item the DRC says this pad should connect to (if any)."""
    txt = open(RPT).read()
    for blk in txt.split("[unconnected_items]")[1:]:
        blk = blk[:700]
        if f"Pad {num} [GND] of {ref} " not in blk: continue
        for xs, ys, what in re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): ([^\n]*)", blk):
            if f"of {ref} " not in what and "Zone" not in what:
                return V(float(xs), float(ys))
    return None

def unconnected_gnd_pads():
    subprocess.run(["kicad-cli", "pcb", "drc", "-o", RPT, PCB], capture_output=True)
    out = []
    for blk in open(RPT).read().split("[unconnected_items]")[1:]:
        for ref_pad in re.findall(r"Pad (\S+) \[GND\] of (\S+) on", blk[:700]):
            out.append((ref_pad[1], ref_pad[0]))
    return sorted(set(out))

tried = set()
for it in range(3):
    pads = [p_ for p_ in unconnected_gnd_pads() if p_ not in tried]
    tried |= set(pads)
    if not pads: break
    combs = [(f.FindPadByNumber("2"), f.FindPadByNumber("1")) for f in board.GetFootprints()
             if f.GetReference().startswith("SW")]
    zones = {z.GetLayer(): z for z in board.Zones() if z.GetNetCode() == gnd.GetNetCode()}
    added = 0
    for ref, num in pads:
        pad = board.FindFootprintByReference(ref).FindPadByNumber(num)
        layer = pcbnew.B_Cu if pad.IsOnLayer(pcbnew.B_Cu) else pcbnew.F_Cu
        far = pcbnew.F_Cu if layer == pcbnew.B_Cu else pcbnew.B_Cu
        fill = zones[far].GetFilledPolysList(far)
        items = other_copper(layer, gnd.GetNetCode())
        far_items = other_copper(far, gnd.GetNetCode())
        px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
        done = False
        P0 = pad.GetPosition()
        for rr in [0.8 + 0.2 * i for i in range(26)]:
            for k in range(36):
                a = 2 * math.pi * k / 36
                x, y = px + rr * math.cos(a), py + rr * math.sin(a)
                ring = [(x + 0.5 * math.cos(b), y + 0.5 * math.sin(b)) for b in [j * math.pi / 4 for j in range(8)]]
                via = pcbnew.SHAPE_CIRCLE(V(x, y), MM(0.3))
                in_pour = all(fill.Contains(V(qx, qy)) for qx, qy in ring + [(x, y)])
                on_ring = far == pcbnew.F_Cu and any(
                    o.HitTest(V(x, y)) and not i_.GetEffectiveShape(far).Collide(via, MM(0.2))
                    for o, i_ in combs)
                if not (in_pour or on_ring): continue
                far_ok = clear(via, far_items, far) if in_pour else True
                if not (clear(via, items, layer) and far_ok and edge_ok(x, y, 0.3)): continue
                # straight, or L-shaped (x first / y first)
                for mid in (None, V(x, py), V(px, y)):
                    pts = [P0, V(x, y)] if mid is None else [P0, mid, V(x, y)]
                    if path_ok(pts, items, layer, 0.3):
                        for a_, b_ in zip(pts, pts[1:]):
                            t = pcbnew.PCB_TRACK(board); t.SetStart(a_); t.SetEnd(b_)
                            t.SetWidth(MM(0.3)); t.SetLayer(layer); t.SetNet(gnd); board.Add(t)
                        v = pcbnew.PCB_VIA(board); v.SetPosition(V(x, y)); v.SetWidth(MM(0.6))
                        v.SetDrill(MM(0.3)); v.SetNet(gnd); board.Add(v)
                        added += 1; done = True; break
                if done: break
            if done: break
        if not done:
            # fallback: link to other GND copper nearby (same-part GND pins via the part's
            # centreline, or any GND pad / via within 8 mm by a straight or L path)
            fp = board.FindFootprintByReference(ref); c = fp.GetPosition()
            targets = [q.GetPosition() for q in fp.Pads() if q.GetNetCode() == gnd.GetNetCode() and q.GetNumber() != num]
            targets += [t.GetPosition() for t in board.GetTracks()
                        if t.GetClass() == "PCB_VIA" and t.GetNetCode() == gnd.GetNetCode()]
            targets = sorted(targets, key=lambda T: math.hypot(mm(T.x) - px, mm(T.y) - py))
            for T in targets:
                if math.hypot(mm(T.x) - px, mm(T.y) - py) > 8: break
                vertical = fp.GetOrientationDegrees() % 180 == 90
                cl = (lambda Q: V(mm(c.x), mm(Q.y))) if vertical else (lambda Q: V(mm(Q.x), mm(c.y)))
                for pts in ([P0, T], [P0, V(mm(T.x), py), T], [P0, V(px, mm(T.y)), T], [P0, cl(P0), cl(T), T]):
                    if path_ok(pts, items, layer, 0.25):
                        for a_, b_ in zip(pts, pts[1:]):
                            if a_ == b_: continue
                            t = pcbnew.PCB_TRACK(board); t.SetStart(a_); t.SetEnd(b_)
                            t.SetWidth(MM(0.25)); t.SetLayer(layer); t.SetNet(gnd); board.Add(t)
                        added += 1; done = True; break
                if done: break
        if not done and ref.startswith("SW") and layer == pcbnew.F_Cu:
            # isolated comb ring: via on the ring, short B.Cu track to nearby GND copper
            fp = board.FindFootprintByReference(ref); c = fp.GetPosition()
            inner = fp.FindPadByNumber("1").GetEffectiveShape(pcbnew.F_Cu)
            b_items = other_copper(pcbnew.B_Cu, gnd.GetNetCode())
            gtargets = [q.GetPosition() for f in board.GetFootprints() for q in f.Pads()
                        if q.GetNetCode() == gnd.GetNetCode() and q.IsOnLayer(pcbnew.B_Cu)]
            for t in board.GetTracks():
                if t.GetNetCode() == gnd.GetNetCode() and t.IsOnLayer(pcbnew.B_Cu):
                    gtargets += [t.GetStart(), t.GetEnd()]
            partner = drc_partner(ref, num)
            if partner is not None:      # the item the DRC pairs it with comes first
                hit = [t for t in board.GetTracks() if t.GetNetCode() == gnd.GetNetCode()
                       and t.IsOnLayer(pcbnew.B_Cu) and t.HitTest(partner, MM(0.05))]
                pts_ = [q for t in hit for q in (t.GetStart(), t.GetEnd())] or [partner]
                gtargets = pts_ + gtargets
            for a10 in range(0, 3600, 50):
                if done: break
                a = math.radians(a10 / 10)
                for rr in (5.3, 5.4, 5.2, 5.5):
                    rp = V(mm(c.x) + rr * math.cos(a), mm(c.y) + rr * math.sin(a))
                    vs = pcbnew.SHAPE_CIRCLE(rp, MM(0.3))
                    if not pad.HitTest(rp) or inner.Collide(vs, MM(0.2)): continue
                    if not (clear(vs, b_items, pcbnew.B_Cu) and edge_ok(mm(rp.x), mm(rp.y), 0.3)): continue
                    first = gtargets[:2] if partner is not None else []
                    rest = sorted(gtargets[len(first):], key=lambda T: math.hypot(mm(T.x) - mm(rp.x), mm(T.y) - mm(rp.y)))[:6]
                    for T in first + rest:
                        if math.hypot(mm(T.x) - mm(rp.x), mm(T.y) - mm(rp.y)) > 6: continue
                        for pts in ([rp, T], [rp, V(mm(T.x), mm(rp.y)), T], [rp, V(mm(rp.x), mm(T.y)), T]):
                            if path_ok(pts, b_items, pcbnew.B_Cu, 0.25):
                                for a_, b_ in zip(pts, pts[1:]):
                                    if a_ == b_: continue
                                    t = pcbnew.PCB_TRACK(board); t.SetStart(a_); t.SetEnd(b_)
                                    t.SetWidth(MM(0.25)); t.SetLayer(pcbnew.B_Cu); t.SetNet(gnd); board.Add(t)
                                v = pcbnew.PCB_VIA(board); v.SetPosition(rp); v.SetWidth(MM(0.6))
                                v.SetDrill(MM(0.3)); v.SetNet(gnd); board.Add(v)
                                added += 1; done = True; break
                        if done: break
                    if done: break
        print(f"  {ref}.{num}: {'escape added' if done else 'NO free spot'}")
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
    print(f"GND escape pass {it}: {len(pads)} pads, {added} escapes")
    if not added: break

# drop exact duplicate vias / track segments (repeated escapes)
seen, dup = set(), []
for t in board.GetTracks():
    if t.GetClass() == "PCB_VIA":
        k = ("v", t.GetPosition().x, t.GetPosition().y)
    else:
        a_, b_ = sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)])
        k = ("t", t.GetLayer(), a_, b_)
    if k in seen: dup.append(t)
    else: seen.add(k)
for t in dup: board.Delete(t)
print("duplicates removed:", len(dup))
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(PCB)
