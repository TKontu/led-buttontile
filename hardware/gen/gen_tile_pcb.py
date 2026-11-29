#!/usr/bin/env python3
"""Place the tile PCB from the schematic netlist (KiCad 9 pcbnew API).

Front (F.Cu): key combs only.  Back (B.Cu): everything else.
Key (c, r) centre = (7.5 + 15c, 7.5 + 15r) mm from the board's top-left corner.
Writes hardware/tile/tile.kicad_pcb (unrouted). Re-run after schematic changes;
it rebuilds the board from scratch (routing is done afterwards).
"""
import os, re, subprocess, xml.etree.ElementTree as ET
import pcbnew

HW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILE = os.path.join(HW, "tile")
LIBS = {"moodboard": os.path.join(HW, "lib", "moodboard.pretty")}
SYSFP = "/usr/share/kicad/footprints"
OX, OY = 100.0, 100.0          # board origin on the sheet
W, H, P = 90.0, 120.0, 15.0
MM = pcbnew.FromMM

def key(c, r): return (OX + 7.5 + P * c, OY + 7.5 + P * r)

# ---------------------------------------------------------------- netlist
xmlf = os.path.join(TILE, "tile_netlist.xml")
subprocess.run(["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
                "-o", xmlf, os.path.join(TILE, "tile.kicad_sch")], check=True, capture_output=True)
root = ET.parse(xmlf).getroot()
comps = {}
for c in root.find("components"):
    sp = c.find("sheetpath").get("tstamps")
    comps[c.get("ref")] = dict(value=c.findtext("value"), fp=c.findtext("footprint"),
                               path=sp + c.find("tstamps").text,
                               props={p.get("name"): p.get("value") for p in c.findall("property")})
padnet = {}
for n in root.find("nets"):
    for node in n: padnet[(node.get("ref"), node.get("pin"))] = n.get("name")

# ---------------------------------------------------------------- placement
# Even rows run +x (LED rot 0), odd rows run -x (LED rot 180); s = +1 / -1.
# With that, each LED's VDD pad faces the row boundary shared with its partner row,
# where one +5V rail serves both rows (y = 15, 45, 75, 105).
def sgn(r): return 1 if r % 2 == 0 else -1
place = {}   # ref -> (x, y, rot, back)
cell_of = {}
for ref, c in comps.items():
    m = re.fullmatch(r"C(\d)R(\d)", c["value"])
    if ref.startswith("SW"):
        k = int(ref[2:]) - 1; cc, r = k // 8, k % 8
        place[ref] = (*key(cc, r), 45 * sgn(r), False)
        place[f"R{k+1}"] = (key(cc, r)[0], key(cc, r)[1] - 3.2 * sgn(r), 0, True)
        cell_of[ref] = (cc, r); cell_of[f"R{k+1}"] = (cc, r)
    elif ref.startswith("D") and m:
        cc, r = int(m[1]) - 1, int(m[2]) - 1
        x, y = key(cc, r)
        place[ref] = (x, y, 0 if sgn(r) > 0 else 180, True)
        place["C" + ref[1:]] = (x, y + 3.2 * sgn(r), 0, True)
        cell_of[ref] = cell_of["C" + ref[1:]] = (cc, r)
# 74HC165 per column on column boundaries, spread over three row gaps
# Centred beside a key (not on a cell corner): corner pins then sit ~6.5 mm from the
# nearest key centre, clear of the front combs (r 5.6), so GND pins can drop vias.
# (x, y, cap_dy): decoupling cap above/below the chip, away from the +5V rails.
chip = {11: (15, 37.5, -6.6), 12: (45, 37.5, -6.6), 13: (75, 37.5, -6.6),     # top blocks (rows 1-4)
        14: (75, 82.5, 6.6), 15: (45, 82.5, 6.6), 16: (15, 82.5, 6.6)}         # bottom blocks (rows 5-8)
# Each chip reads a 2-column x 4-row block (gen_tile_sch.py BLOCKS) and sits on the column
# boundary between its two columns, beside the block's third row; caps go into the
# non-rail row gaps (y = 30 / 90).
for n, (x, y, cdy) in chip.items():
    place[f"U{n}"] = (OX + x, OY + y, 90, True)
    place[f"C{90+n}"] = (OX + x, OY + y + cdy, 0, True)
place["J1"] = (OX + 30, OY + 30, 0, True)
place["J2"] = (OX + 45, OY + 60, 180, True)
place["J3"] = (OX + 28.545, OY + 46.545, -45, True)  # THT 18 AWG holes; site found by tile/route/tht_site.py
for ref, x in (("C201", 39.5), ("C202", 42.0), ("C203", 48.0)):
    place[ref] = (OX + x, OY + 30, 90, True)
for ref, x, y in (("C204", 63.5, 90), ("U1", 67, 90), ("C205", 70.5, 90),   # 3.3 V LDO
                  ("U2", 52, 30), ("C206", 55.5, 30)):                       # CLK/PL buffer
    place[ref] = (OX + x, OY + y, 90 if ref.startswith("C") else 0, True)
missing = set(comps) - set(place)
assert not missing, missing
RAILS_Y = [15, 45, 75, 105]
SPINE_X = [1.6]          # left spine only; right edge is needed for column-6 GND vias
MOUNT = [(60, 30), (60, 90), (15, 60), (75, 60)]
LOCATE = [(30, 90), (60, 60)]

# ---------------------------------------------------------------- board
board = pcbnew.CreateEmptyBoard() if hasattr(pcbnew, "CreateEmptyBoard") else pcbnew.BOARD()
ds = board.GetDesignSettings()
ds.SetCopperLayerCount(2)
ds.m_TrackMinWidth, ds.m_MinClearance = MM(0.15), MM(0.15)
ds.m_CopperEdgeClearance = MM(0.2)
ds.m_ViasMinSize, ds.m_MinThroughDrill = MM(0.5), MM(0.3)
nc = ds.m_NetSettings.GetDefaultNetclass()
nc.SetClearance(MM(0.18)); nc.SetTrackWidth(MM(0.2)); nc.SetViaDiameter(MM(0.6)); nc.SetViaDrill(MM(0.3))

nets = {}
for name in sorted(set(padnet.values())):
    ni = pcbnew.NETINFO_ITEM(board, name); board.Add(ni); nets[name] = ni

def load(fpid):
    lib, name = fpid.split(":")
    return pcbnew.FootprintLoad(LIBS.get(lib, f"{SYSFP}/{lib}.pretty"), name)

for ref, c in sorted(comps.items()):
    fp = load(c["fp"])
    fp.SetReference(ref); fp.SetValue(c["value"])
    fp.SetPath(pcbnew.KIID_PATH(c["path"]))
    fp.SetFPIDAsString(c["fp"])
    if "LCSC" in c["props"]: fp.SetField("LCSC", c["props"]["LCSC"])
    if ref.startswith("J"): fp.SetDNP(True); fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
    for pad in fp.Pads():
        n = padnet.get((ref, pad.GetNumber()))
        if n: pad.SetNet(nets[n])
    x, y, rot, back = place[ref]
    board.Add(fp)
    fp.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
    if back: fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    fp.SetOrientationDegrees(rot)
    # silkscreen: only IC / connector references; drop imported clutter (LCSC ids, "GND" texts)
    for f in fp.GetFields():
        f.SetVisible(f.IsReference() and ref.startswith(("U", "J")))
    for g in list(fp.GraphicalItems()):
        if isinstance(g, pcbnew.PCB_TEXT) and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) \
                and not ref.startswith("J"):
            fp.Remove(g)

# outline
pts = [(OX, OY), (OX + W, OY), (OX + W, OY + H), (OX, OY + H)]
for a, b in zip(pts, pts[1:] + pts[:1]):
    s = pcbnew.PCB_SHAPE(board); s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(pcbnew.VECTOR2I(MM(a[0]), MM(a[1]))); s.SetEnd(pcbnew.VECTOR2I(MM(b[0]), MM(b[1])))
    s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); board.Add(s)
# M2 mounting holes at key-corner intersections (clear of combs, LEDs and chips)
for i, (x, y) in enumerate(MOUNT):
    h = load("MountingHole:MountingHole_2.2mm_M2"); h.SetReference(f"H{i+1}")
    h.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))); board.Add(h)
# 1.5 mm locating holes for the silicone sheet pins
for i, (x, y) in enumerate(LOCATE):
    h = load("MountingHole:MountingHole_2.2mm_M2"); h.SetReference(f"H{i+11}")
    h.SetValue("LOCATE_1.5mm")
    for pad in h.Pads(): pad.SetDrillSize(pcbnew.VECTOR2I(MM(1.5), MM(1.5))); pad.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(MM(1.5), MM(1.5)))
    h.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y))); board.Add(h)
# silkscreen
t = pcbnew.PCB_TEXT(board); t.SetText("MOOD BOARD TILE rev A"); t.SetLayer(pcbnew.B_SilkS)
t.SetPosition(pcbnew.VECTOR2I(MM(OX + 45), MM(OY + 90))); t.SetMirrored(True)
t.SetTextSize(pcbnew.VECTOR2I(MM(1.2), MM(1.2))); board.Add(t)

# ---------------------------------------------------------------- pre-routing
def V(x, y): return pcbnew.VECTOR2I(MM(x), MM(y))
def mm(v): return pcbnew.ToMM(v)
def track(a, b, net, w=0.25, layer=pcbnew.B_Cu):
    t = pcbnew.PCB_TRACK(board); t.SetStart(a); t.SetEnd(b); t.SetWidth(MM(w))
    t.SetLayer(layer); t.SetNet(nets[net]); t.SetLocked(True); board.Add(t)
    if net != "GND": SEGS.append((mm(a.x), mm(a.y), mm(b.x), mm(b.y), w / 2))
SEGS = []
def via(p, net, d=0.6, drill=0.3):
    v = pcbnew.PCB_VIA(board); v.SetPosition(p); v.SetWidth(MM(d)); v.SetDrill(MM(drill))
    v.SetNet(nets[net]); v.SetLocked(True); board.Add(v); VIAS.append((mm(p.x), mm(p.y))); return p
VIAS = []
FP = lambda ref: board.FindFootprintByReference(ref)
def padpos(ref, num): return FP(ref).FindPadByNumber(num).GetPosition()
def orient_pad(ref, num, want_x_sign, key_x):
    """Rotate a 2-pad part 180 deg if pad `num` is not on the wanted side."""
    if (mm(padpos(ref, num).x) - key_x) * want_x_sign < 0:
        FP(ref).SetOrientationDegrees(FP(ref).GetOrientationDegrees() + 180)

def free(x, y, fx, fy, r=0.3, clr=0.35):
    """Via at (x, y) plus a track from (fx, fy) clear of other-net pads, holes and rails?"""
    import math
    def seg_box_dist(bb):
        # sample the segment, distance to the pad box
        best = 1e9
        for i in range(21):
            px, py = fx + (x - fx) * i / 20, fy + (y - fy) * i / 20
            dx = max(mm(bb.GetLeft()) - px, 0, px - mm(bb.GetRight()))
            dy = max(mm(bb.GetTop()) - py, 0, py - mm(bb.GetBottom()))
            best = min(best, math.hypot(dx, dy) - (r if i == 20 else 0.15))
        return best
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname() == "GND" and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH: continue
            if p.GetLayerSet().Contains(pcbnew.B_Cu) or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH \
                    or p.GetDrillSize().x > 0:
                if seg_box_dist(p.GetBoundingBox()) < clr: return False
    for ry in RAILS_Y:
        if abs(y - (OY + ry)) < 0.3 + r + clr: return False
    for lx, ly in LED_XY:                                  # stay off the LED cutouts
        for i in range(21):
            px, py = fx + (x - fx) * i / 20, fy + (y - fy) * i / 20
            if abs(px - lx) < 1.7 + 0.35 and abs(py - ly) < 1.5 + 0.35: return False
    for sxp in SPINE_X:
        if abs(x - (OX + sxp)) < 0.3 + r + clr: return False
    def pts(x1, y1, x2, y2, n=25): return [(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(n + 1)]
    mine = pts(fx, fy, x, y)
    for vx, vy in VIAS:
        if math.hypot(x - vx, y - vy) < 2 * r + clr: return False
        if min(math.hypot(px - vx, py - vy) for px, py in mine) < r + 0.15 + clr: return False
    for x1, y1, x2, y2, hw in SEGS:
        other = pts(x1, y1, x2, y2, 40)
        if min(math.hypot(px - qx, py - qy) for px, py in mine[::2] for qx, qy in other[::2]) < hw + 0.15 + clr: return False
    if not (OX + 0.8 < x < OX + W - 0.8 and OY + 0.8 < y < OY + H - 0.8): return False
    return True

def comb_via(sw, fx, fy, r=0.3, clr=0.25):
    """Point on the inner comb (pad 1) with >= clr to the GND comb, nearest to (fx, fy)."""
    import math
    fp = FP(sw); c = fp.GetPosition(); cx, cy = mm(c.x), mm(c.y)
    inner = fp.FindPadByNumber("1")
    outer = fp.FindPadByNumber("2").GetEffectivePolygon(pcbnew.F_Cu)
    best = None
    pref = math.atan2(fy - cy, fx - cx)
    for da in range(0, 1800, 25):              # search outward from the preferred angle
        a = pref + math.radians((da / 10) * (1 if (da // 25) % 2 else -1))
        for i in range(12):
            rr = 3.9 + i * 0.12
            x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
            p = V(x, y)
            if not inner.HitTest(p) or outer.Collide(p, MM(r + clr)): continue
            if math.hypot(x - cx, y - cy) < 3.9: continue      # stay off the LED pads on the back
            return p
    raise AssertionError(sw)

def ring_via(sw, fx, fy, r=0.3, clr=0.2):
    """Point on the outer comb ring (pad 2) clear of the inner comb, nearest to (fx, fy)."""
    import math
    fp = FP(sw); c = fp.GetPosition(); cx, cy = mm(c.x), mm(c.y)
    inner = fp.FindPadByNumber("1").GetEffectivePolygon(pcbnew.F_Cu)
    outer = fp.FindPadByNumber("2")
    best = None
    for a10 in range(0, 3600, 25):
        a = math.radians(a10 / 10)
        for rr in (5.4, 5.3, 5.5, 5.2):
            x, y = cx + rr * math.cos(a), cy + rr * math.sin(a)
            p = V(x, y)
            if not outer.HitTest(p) or inner.Collide(p, MM(r + clr)): continue
            if not free(x, y, fx, fy): continue
            d = math.hypot(x - fx, y - fy)
            if best is None or d < best[0]: best = (d, p)
            break
    return best[1] if best else None      # None: leave it to fix_tile_pcb.py after the pours

LED_XY = [(mm(f.GetPosition().x), mm(f.GetPosition().y)) for f in board.GetFootprints()
          if f.GetReference().startswith("D")]

# +5V rails and edge spines
for y in RAILS_Y:
    track(V(OX + SPINE_X[0], OY + y), V(OX + 85.2, OY + y), "+5V", 0.6)
for x in SPINE_X:
    track(V(OX + x, OY + RAILS_Y[0]), V(OX + x, OY + RAILS_Y[-1]), "+5V", 0.6)

def path_free(pts, w=0.3, clr=0.25, net="GND"):
    """Collision check for a pre-routed B.Cu path against other-net pads/tracks and LED cutouts."""
    import math
    others = [t for t in board.GetTracks() if t.GetNetname() != net]
    for fp in board.GetFootprints():
        others += [p for p in fp.Pads() if p.GetNetname() != net
                   and (p.IsOnLayer(pcbnew.B_Cu) or p.GetDrillSize().x > 0)]
    for a_, b_ in zip(pts, pts[1:]):
        seg = pcbnew.SHAPE_SEGMENT(a_, b_, MM(w))
        if any(o.GetEffectiveShape(pcbnew.B_Cu).Collide(seg, MM(clr)) for o in others): return False
        for i in range(21):
            px = mm(a_.x) + (mm(b_.x) - mm(a_.x)) * i / 20; py = mm(a_.y) + (mm(b_.y) - mm(a_.y)) * i / 20
            if any(abs(px - lx) < 1.7 + 0.3 + w / 2 and abs(py - ly) < 1.5 + 0.3 + w / 2 for lx, ly in LED_XY):
                return False
    return True

def l_paths(a_, b_):
    yield [a_, b_]
    yield [a_, V(mm(b_.x), mm(a_.y)), b_]
    yield [a_, V(mm(a_.x), mm(b_.y)), b_]

def add_path(pts, net="GND", w=0.3):
    for a_, b_ in zip(pts, pts[1:]):
        if a_ != b_: track(a_, b_, net, w)

# Local GND tree per 74HC165: pin 15 -> under the body -> pin 8 -> decoupling cap GND -> via
# into the front pour at the cell corner (no comb there). Blocked LEDs can tie into it.
CHIP_GND = []
TREES = [(f"U{n}", "8", f"C{90+n}", "15") for n in chip] + [("U1", "1", "C205", None), ("U2", "2", "C206", None)]
for U, gpin, Cd, gpin2 in TREES:
    c = FP(U).GetPosition(); p8 = padpos(U, gpin)
    if gpin2:
        p15 = padpos(U, gpin2)
        add_path([p15, V(mm(c.x), mm(p15.y)), V(mm(c.x), mm(p8.y)), p8])
        CHIP_GND += [p8, p15]
    # cap GND pad toward pin 8 if possible
    if abs(mm(padpos(Cd, "2").x) - mm(p8.x)) > abs(mm(padpos(Cd, "1").x) - mm(p8.x)):
        FP(Cd).SetOrientationDegrees(FP(Cd).GetOrientationDegrees() + 180)
    cg = padpos(Cd, "2")
    pth = next((q for q in l_paths(p8, cg) if path_free(q)), None)
    if pth: add_path(pth)
    else:
        # no path to the cap: drop a GND via right next to the pin instead
        import math
        done_ = False
        for rr in [0.9 + 0.15 * i for i in range(10)]:
            for kk in range(24):
                a = 2 * math.pi * kk / 24
                x, y = mm(p8.x) + rr * math.cos(a), mm(p8.y) + rr * math.sin(a)
                near_key = min(math.hypot(x - key(i % 6, i // 6)[0], y - key(i % 6, i // 6)[1]) for i in range(48))
                if near_key < 6.4 or not path_free([p8, V(x, y)], 0.25) or not free(x, y, mm(p8.x), mm(p8.y)): continue
                track(p8, via(V(x, y), "GND"), "GND", 0.25); done_ = True; break
            if done_: break
        print(("pin GND via for " if done_ else "WARN: no GND path at all for ") + U)
    import math
    placed = False
    for rr in [1.0 + 0.25 * i for i in range(10)]:
        for kk in range(24):
            a = 2 * math.pi * kk / 24
            x, y = mm(cg.x) + rr * math.cos(a), mm(cg.y) + rr * math.sin(a)
            near_key = min(math.hypot(x - key(i % 6, i // 6)[0], y - key(i % 6, i // 6)[1]) for i in range(48))
            if near_key < 6.4 or not path_free([cg, V(x, y)]) or not free(x, y, mm(cg.x), mm(cg.y)): continue
            track(cg, via(V(x, y), "GND"), "GND", 0.3); placed = True; break
        if placed: break
    if not placed: print("WARN: no GND via for", Cd)

for k in range(48):
    cc, r = k // 8, k % 8; s_ = sgn(r); kx, ky = key(cc, r)
    sw, R = f"SW{k+1}", f"R{k+1}"
    d = next(ref for ref, v in cell_of.items() if v == (cc, r) and ref.startswith("D"))
    C = "C" + d[1:]
    pads = {p.GetNetname(): p.GetPosition() for p in FP(d).Pads()}
    vdd, gnd = pads["+5V"], pads["GND"]
    vx = mm(vdd.x)
    track(vdd, V(vx, ky + 7.5 * s_), "+5V", 0.4)                  # VDD stub to rail
    orient_pad(C, "1", 1 if vx > kx else -1, kx)                  # cap +5V pad on stub side
    c1, c2 = padpos(C, "1"), padpos(C, "2")
    track(c1, V(vx, mm(c1.y)), "+5V", 0.4)
    # Comb via + pull-up normally sit on the +x side. If a 165 sits right of this cell and the
    # LED's GND pad also faces +x, mirror them to -x so the GND pad can reach its comb ring.
    chip_right = any(abs(OX + x_ - (kx + 7.5)) < 0.1 and abs(OY + y_ - ky) < 0.1 for x_, y_, _ in chip.values())
    side = -1 if (chip_right and mm(gnd.x) > kx) else 1
    cv = comb_via(sw, kx + 3.11 * side, ky - 3.11 * s_)           # comb inner-ring via
    net = f"KEY_C{cc+1}R{r+1}"
    via(cv, net)
    orient_pad(R, "2", side, kx)
    track(padpos(R, "2"), cv, net, 0.25)
    # GND vias land on the comb's outer (GND) ring, so they add no obstacle on the front
    SKIPPED = globals().setdefault("SKIPPED", [])
    for pad_pos, who in ((c2, C), (gnd, d)):
        rv = ring_via(sw, mm(pad_pos.x), mm(pad_pos.y))
        if rv is None:
            # tie into the nearest 165 GND tree instead
            import math
            tgt = sorted(CHIP_GND, key=lambda q: math.hypot(mm(q.x) - mm(pad_pos.x), mm(q.y) - mm(pad_pos.y)))
            pth = next((q for t_ in tgt[:4] if math.hypot(mm(t_.x) - mm(pad_pos.x), mm(t_.y) - mm(pad_pos.y)) < 10
                        for q in l_paths(pad_pos, t_) if path_free(q)), None)
            if pth: add_path(pth); print("tied to 165 GND:", who); continue
            SKIPPED.append(who); continue
        track(pad_pos, via(rv, "GND"), "GND", 0.3)

out = os.path.join(TILE, "tile.kicad_pcb")
board.Save(out)
board.Save(os.path.join(TILE, "tile_placed.kicad_pcb"))   # unrouted copy: route_tile_pcb.py starts from it
print("placed", len(comps), "parts ->", out, "| GND via left to post-route fix:", globals().get("SKIPPED", []))
