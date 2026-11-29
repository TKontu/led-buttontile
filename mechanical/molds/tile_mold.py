"""Parametric two-part mold for one 6x8 silicone keypad tile (CadQuery).

Key geometry is copied from the proven 4x4 mold (MoldBase.stl / MoldLid.stl, measured):
10 mm rounded-square hollow keys, 10 mm tall, 1.6 mm web, thin hinge skirt, contact face
1.2 mm above the PCB. Changes: 6x8 grid matching tile.kicad_pcb, round 5.4 mm light core,
carbon contact ring on a pedestal (capture lip), vent grooves, PCB locating pins, screw holes.

Coordinates: X = pcb_x - 145, Y = 160 - pcb_y (front view), Z up from the PCB front face.
Silicone underside sits at Z = 0. Run: python3 tile_mold.py  -> out/*.stl, out/*.step
"""
import cadquery as cq, os

# ---- tile / grid (from tile.kicad_pcb) ----
COLS, ROWS, PITCH = 6, 8, 15.0
SHEET_W, SHEET_H = 90.0 - 0.2, 120.0 - 0.2           # 0.1 mm gap to the neighbour tile each side
def key_xy(i, j): return (-37.5 + PITCH * i, 52.5 - PITCH * j)
def pcb(x, y): return (x - 145.0, 160.0 - y)
SCREW_HOLES = [pcb(160, 130), pcb(115, 160), pcb(175, 160), pcb(160, 190)]   # H1-H4, M2
LOCATING = [pcb(130, 190), pcb(160, 160)]                                    # H11, H12 (1.5 mm)

# ---- key profile (measured from the old mold, old y -> Z = y + 1.6) ----
WEB = 1.6               # web thickness
CAP, CAP_R, CAP_H = 10.0, 1.5, 10.0
CAP_TOP_FIL, CAP_BASE_FIL = 1.4, 1.3
CORE_D, CORE_TOP = 5.4, 9.6        # light hollow (old: 5.4 sq r2, made round to clear the ring)
CORE_FIL = 1.3
FACE_Z = 1.2                       # contact face height above the PCB (old design, = travel)
POCKET, POCKET_R = 9.18, 1.13      # plunger face outline
HINGE, HINGE_R, HINGE_Z, HINGE_FIL = 12.0, 2.5, 2.8, 1.25   # hinge recess under the skirt

# ---- carbon contact ring (punched from Adafruit 5464, 0.5 mm) ----
RING_ID, RING_OD, RING_T = 6.0, 9.0, 0.5
LIP = 0.25                         # pedestal is LIP narrower on each edge -> capture lip
PED_H = 0.2                        # lip thickness

# ---- venting, mounting ----
VENT_W, VENT_D = 0.8, 0.4          # grooves along every row, open at both sheet edges
SCREW_D = 2.6
PIN_D, PIN_L = 1.3, 1.2            # silicone pins into the 1.5 mm PCB holes

# ---- mold body ----
MARGIN, TOP_WALL, LID_T = 9.0, 2.0, 3.0
ALIGN_INSET = 2.5                  # alignment pin centre from the mold edge
ALIGN_D, ALIGN_H, ALIGN_CLR = 3.0, 3.5, 0.3
OVERFLOW_D = 2.5
CUP_VENT_D, CUP_VENT_R = 1.0, 5.2  # vents at all four pocket corners (top of the inverted cup with the lid on top)
EDGE_VENT_D, EDGE_VENT_IN = 1.5, 1.0   # perimeter vents at every key-gap line, centre this far inside the sheet edge
PORT_XY = (0.0, 0.0)               # fill port at the centre key-gap corner (shortest flow through the web)
PORT_TOP_D, PORT_BOT_D, PORT_H, PORT_HOLE_D, PORT_BOSS_D = 7.0, 3.5, 8.0, 2.5, 12.0   # taper fits Luer and catheter tips
SPILL_LAND, SPILL_W, SPILL_D = 1.0, 2.5, 1.5   # spill groove in the base underside around the sheet
SPILL_EXIT_W, SPILL_EXIT_D = 3.0, 1.0          # exits from the groove to the mold edge, mid each side
MOLD_W, MOLD_H = SHEET_W + 2 * MARGIN, SHEET_H + 2 * MARGIN
BASE_TOP = WEB + CAP_H + TOP_WALL

def rsq(size, r, z0, h):
    return cq.Workplane("XY").workplane(offset=z0).rect(size, size).extrude(h).edges("|Z").fillet(r)

def ring(id_, od, z0, h):
    return cq.Workplane("XY").workplane(offset=z0).circle(od / 2).circle(id_ / 2).extrude(h)

def lid_key():
    """Everything the lid occupies under/inside one key, centred at the origin."""
    hinge = rsq(HINGE, HINGE_R, 0, HINGE_Z).faces(">Z").edges().fillet(HINGE_FIL)
    hinge = hinge.cut(rsq(POCKET, POCKET_R, FACE_Z, HINGE_Z))
    core = (cq.Workplane("XY").workplane(offset=FACE_Z - 0.01).circle(CORE_D / 2)
            .extrude(CORE_TOP - FACE_Z + 0.01).faces(">Z").edges().fillet(CORE_FIL))
    ped = ring(CORE_D - 0.2, RING_OD - 2 * LIP, FACE_Z - 0.01, PED_H + 0.01)   # outer lip only; inner slot would trap air
    return hinge.union(core).union(ped)

def ring_insert():
    return ring(RING_ID, RING_OD, FACE_Z + PED_H, RING_T)

def silicone_cell(lk):
    web = cq.Workplane("XY").box(PITCH, PITCH, WEB, centered=(True, True, False))
    cap = rsq(CAP, CAP_R, WEB, CAP_H).faces(">Z").edges().fillet(CAP_TOP_FIL)
    cell = web.union(cap)
    cell = cell.edges(cq.selectors.BoxSelector((-6, -6, WEB - 0.01), (6, 6, WEB + 0.01))).fillet(CAP_BASE_FIL)
    return cell.cut(lk).cut(ring_insert())

def pattern(obj):
    out = None
    for i in range(COLS):
        for j in range(ROWS):
            o = obj.translate((*key_xy(i, j), 0))
            out = o if out is None else out.union(o)
    return out

def build():
    lk = lid_key()
    sheet_box = cq.Workplane("XY").box(SHEET_W, SHEET_H, 50, centered=(True, True, False))
    sil = pattern(silicone_cell(lk)).intersect(sheet_box)
    # lid features: key cores/hinges, vent ridges, screw-hole posts
    feats = pattern(lk)
    for j in range(ROWS):
        y = key_xy(0, j)[1]
        feats = feats.union(cq.Workplane("XY").center(0, y).rect(SHEET_W, VENT_W).extrude(VENT_D))
    for x, y in SCREW_HOLES:
        feats = feats.union(cq.Workplane("XY").center(x, y).circle(SCREW_D / 2).extrude(WEB))
    sil = sil.cut(feats)
    for x, y in LOCATING:
        sil = sil.union(cq.Workplane("XY").workplane(offset=-PIN_L).center(x, y).circle(PIN_D / 2).extrude(PIN_L + 0.01))
    rings = pattern(ring_insert())

    align = [(sx * (MOLD_W / 2 - ALIGN_INSET - ALIGN_D / 2), sy * (MOLD_H / 2 - ALIGN_INSET - ALIGN_D / 2)) for sx in (-1, 1) for sy in (-1, 1)]
    base = cq.Workplane("XY").box(MOLD_W, MOLD_H, BASE_TOP, centered=(True, True, False))
    base = base.cut(sil).cut(feats).cut(rings)
    # spill groove: excess squeezes over the narrow land into the groove and out at the exits
    gi_w, gi_h = SHEET_W + 2 * SPILL_LAND, SHEET_H + 2 * SPILL_LAND
    groove = (cq.Workplane("XY").rect(gi_w + 2 * SPILL_W, gi_h + 2 * SPILL_W).extrude(SPILL_D)
              .cut(cq.Workplane("XY").rect(gi_w, gi_h).extrude(SPILL_D)))
    groove = groove.union(cq.Workplane("XY").rect(MOLD_W + 2, SPILL_EXIT_W).extrude(SPILL_EXIT_D))
    groove = groove.union(cq.Workplane("XY").rect(SPILL_EXIT_W, MOLD_H + 2).extrude(SPILL_EXIT_D))
    groove = groove.cut(cq.Workplane("XY").rect(gi_w, gi_h).extrude(SPILL_D))
    base = base.cut(groove)
    for x, y in align:
        base = base.cut(cq.Workplane("XY").center(x, y).circle(ALIGN_D / 2 + ALIGN_CLR / 2).extrude(ALIGN_H + 0.5))

    lid = cq.Workplane("XY").workplane(offset=-LID_T).rect(MOLD_W, MOLD_H).extrude(LID_T).union(feats)
    for x, y in align:
        lid = lid.union(cq.Workplane("XY").center(x, y).circle(ALIGN_D / 2).extrude(ALIGN_H))
    for x, y in LOCATING:
        lid = lid.cut(cq.Workplane("XY").workplane(offset=-LID_T - 1).center(x, y).circle(PIN_D / 2).extrude(LID_T + 1))   # through: no trapped air
    # overflow holes at the free key-gap corners (excess silicone escapes when the lid is pressed down)
    taken = SCREW_HOLES + LOCATING
    for i in range(1, COLS):
        for j in range(1, ROWS):
            x, y = key_xy(i, j)[0] - PITCH / 2, key_xy(i, j)[1] + PITCH / 2
            if min((x - a) ** 2 + (y - b) ** 2 for a, b in taken + [PORT_XY]) > 1:
                lid = lid.cut(cq.Workplane("XY").workplane(offset=-LID_T - 1).center(x, y).circle(OVERFLOW_D / 2).extrude(LID_T + 3))
    # syringe fill port: boss on the lid's outer face with a tapered socket, then a hole into the web
    px, py = PORT_XY
    lid = lid.union(cq.Workplane("XY").workplane(offset=-LID_T - PORT_H).center(px, py).circle(PORT_BOSS_D / 2).extrude(PORT_H))
    taper = cq.Solid.makeCone(PORT_TOP_D / 2, PORT_BOT_D / 2, PORT_H, cq.Vector(px, py, -LID_T - PORT_H - 0.01))
    lid = lid.cut(cq.Workplane("XY").add(taper))
    lid = lid.cut(cq.Workplane("XY").workplane(offset=-LID_T - 0.5).center(px, py).circle(PORT_HOLE_D / 2).extrude(LID_T + 0.51))
    # cup vents: two opposite pocket corners per key, through the lid to the plunger face
    d = CUP_VENT_R / 2 ** 0.5
    for i in range(COLS):
        for j in range(ROWS):
            kx, ky = key_xy(i, j)
            for sx, sy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
                lid = lid.cut(cq.Workplane("XY").workplane(offset=-LID_T - 1).center(kx + sx * d, ky + sy * d)
                              .circle(CUP_VENT_D / 2).extrude(LID_T + 1 + FACE_Z + 0.01))
    # perimeter vents: ends of every web strip and the bands outside the outer rows/columns
    ex, ey = SHEET_W / 2 - EDGE_VENT_IN, SHEET_H / 2 - EDGE_VENT_IN
    gx = [key_xy(i, 0)[0] - PITCH / 2 for i in range(1, COLS)] + [-ex, ex]
    gy = [key_xy(0, j)[1] + PITCH / 2 for j in range(1, ROWS)] + [-ey, ey]
    pts = {(x, y) for x in gx for y in (-ey, ey)} | {(x, y) for x in (-ex, ex) for y in gy}
    for x, y in pts:
        lid = lid.cut(cq.Workplane("XY").workplane(offset=-LID_T - 1).center(x, y).circle(EDGE_VENT_D / 2).extrude(LID_T + 1.01))
    return sil, base, lid, rings

if __name__ == "__main__":
    os.makedirs("out", exist_ok=True)
    sil, base, lid, rings = build()
    for name, o in (("tile_keypad_silicone", sil), ("tile_mold_base", base), ("tile_mold_lid", lid), ("tile_contact_rings", rings)):
        cq.exporters.export(o, f"out/{name}.stl", tolerance=0.05, angularTolerance=0.3)
        cq.exporters.export(o, f"out/{name}.step")
        print(name, "volume %.1f cm3" % (o.val().Volume() / 1000))
