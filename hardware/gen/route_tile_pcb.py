#!/usr/bin/env python3
"""Auto-route the placed tile with Freerouting, then add copper pours.

  python3 hardware/gen/gen_tile_pcb.py     # place (overwrites tile.kicad_pcb)
  python3 hardware/gen/route_tile_pcb.py   # route in place

Power nets (+5V, GND, +3V3) get a wider net class. After routing: GND pour on
F.Cu (merges with the outer comb rings) and B.Cu.
"""
import math, os, re, subprocess, sys
import pcbnew

HW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB = os.path.join(HW, "tile", "tile.kicad_pcb")
WORK = os.path.join(HW, "tile", "route")
JAR = os.path.expanduser("~/.local/share/freerouting/freerouting.jar")
MM = pcbnew.FromMM
PASSES = int(sys.argv[1]) if len(sys.argv) > 1 else 40

os.makedirs(WORK, exist_ok=True)
board = pcbnew.LoadBoard(os.path.join(HW, "tile", "tile_placed.kicad_pcb"))
ns = board.GetDesignSettings().m_NetSettings
pwr = pcbnew.NETCLASS("Power")
pwr.SetTrackWidth(MM(0.4)); pwr.SetClearance(MM(0.2)); pwr.SetViaDiameter(MM(0.8)); pwr.SetViaDrill(MM(0.4))
ns.SetNetclass("Power", pwr)
for n in ("+5V", "+3V3"):
    ns.SetNetclassPatternAssignment(n, "Power")
# GND is not routed (pours + pre-placed vias) but stays in the DSN as obstacles: -inc Ground
gndc = pcbnew.NETCLASS("Ground"); gndc.SetClearance(MM(0.2)); gndc.SetTrackWidth(MM(0.3))
ns.SetNetclass("Ground", gndc); ns.SetNetclassPatternAssignment("GND", "Ground")
board.SynchronizeNetsAndNetClasses(True)

def pour(net, layer, prio):
    z = pcbnew.ZONE(board); z.SetLayer(layer); z.SetNet(board.FindNet(net))
    z.SetAssignedPriority(prio); z.SetLocalClearance(MM(0.25)); z.SetMinThickness(MM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    o = z.Outline(); o.NewOutline()
    for x, y in [(100.3, 100.3), (189.7, 100.3), (189.7, 219.7), (100.3, 219.7)]:
        o.Append(MM(x), MM(y))
    board.Add(z)

def simplify_combs(path):
    """KiCad exports each custom comb pad as one filled outline, so Freerouting sees an 11 mm
    solid GND disc and every via inside it as a violation. Replace the comb padstacks with
    small dummy circles and keep routing out of the comb area on F.Cu with a keepout circle.
    The real comb copper stays in KiCad and the post-route DRC checks it."""
    import re
    txt = open(path).read()
    def block(start):                      # index just past the balanced ( ... ) at start
        depth = 0
        for i in range(start, len(txt)):
            if txt[i] == "(": depth += 1
            elif txt[i] == ")":
                depth -= 1
                if depth == 0: return i + 1
    stacks = set()
    for m in re.finditer(r"\(image moodboard:KeyComb_Ring", txt):
        img = txt[m.start():block(m.start())]
        stacks |= set(re.findall(r"\(pin (\S+) ", img))
    out, i = [], 0
    for m in sorted(re.finditer(r"\(padstack (\S+)", txt), key=lambda m: m.start()):
        if m.group(1) in stacks:
            out.append(txt[i:m.start()])
            out.append(f"(padstack {m.group(1)}\n      (shape (circle F.Cu 400))\n      (attach off)\n    )")
            i = block(m.start())
    txt = "".join(out) + txt[i:]
    # remove the comb pins entirely: each key is already wired (comb via + pull-up track) and
    # GND comes from the pours. Freerouting drops keepouts that enclose an SMD pin centre.
    def strip_pins(m):
        return re.sub(r"\n\s*\(pin [^\n]*", "", m.group(0))
    txt = re.sub(r"\(image moodboard:KeyComb_Ring[^\n]*(?:\n(?!    \(image)[^\n]*)*", strip_pins, txt)
    txt = re.sub(r"\s+SW\d+-[12](?=[\s)])", "", txt)
    # drop the mask-ring outline from the comb images
    while True:
        m = re.search(r"\(image moodboard:KeyComb_Ring[^\n]*\n\s*\(outline", txt)
        if not m: break
        o = txt.index("(outline", m.start()); txt = txt[:o] + txt[block(o):]
    # LED cutouts arrive as rectangular keepouts with no clearance: grow them 0.15 mm
    def grow(m):
        nums = list(map(float, m.group(2).split()))
        xs, ys = nums[0::2], nums[1::2]
        x0, x1, y0, y1 = min(xs) - 150, max(xs) + 150, min(ys) - 150, max(ys) + 150
        return f'{m.group(1)}{x0:g} {y0:g}  {x1:g} {y0:g}  {x1:g} {y1:g}  {x0:g} {y1:g}  {x0:g} {y0:g})'
    txt = re.sub(r'(\(keepout "" \(polygon signal 0\s+)([-\d.\s]+?)\)', grow, txt)
    keep = "".join(f'\n    (keepout "" (circle F.Cu 12000 {x} {y}))'
                   for x, y in re.findall(r"\(place SW\d+ (\S+) (\S+) front", txt))
    st = txt.index("(structure")
    k = txt.index("\n    (via ", st)            # after layers / boundary / existing keepouts
    txt = txt[:k] + keep + txt[k:]
    open(path, "w").write(txt)
    print("combs simplified:", len(stacks), "padstacks")

dsn, ses = os.path.join(WORK, "tile.dsn"), os.path.join(WORK, "tile.ses")
assert pcbnew.ExportSpecctraDSN(board, dsn)
simplify_combs(dsn)
subprocess.run(["/usr/lib/jvm/java-25-openjdk-amd64/bin/java", "-jar", JAR, "-de", dsn, "-do", ses, "-mp", str(PASSES),
                "-inc", "Ground", "--gui.enabled=false"], check=True)
assert pcbnew.ImportSpecctraSES(board, ses)

import math
# No pour keep-outs around the combs: the outer ring is GND too, and the pour cannot fit
# between the 0.3 mm comb gaps, so the front pour simply joins every outer ring.
pour("GND", pcbnew.F_Cu, 0)
pour("GND", pcbnew.B_Cu, 0)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())

# stitch the two GND pours wherever both are solid around a via site (ties islands together)
zf = next(z for z in board.Zones() if z.GetLayer() == pcbnew.F_Cu)
zb = next(z for z in board.Zones() if z.GetLayer() == pcbnew.B_Cu)
F, B = zf.GetFilledPolysList(pcbnew.F_Cu), zb.GetFilledPolysList(pcbnew.B_Cu)
gnd = board.FindNet("GND"); n = 0
holes = [(pcbnew.ToMM(t.GetPosition().x), pcbnew.ToMM(t.GetPosition().y)) for t in board.GetTracks()
         if t.GetClass() == "PCB_VIA"]
holes += [(pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)) for f in board.GetFootprints()
          for p in f.Pads() if p.GetDrillSize().x > 0]
def solid(x, y, r=0.7):
    F, B = zf.GetFilledPolysList(pcbnew.F_Cu), zb.GetFilledPolysList(pcbnew.B_Cu)
    pts = [(x, y)] + [(x + r * math.cos(a), y + r * math.sin(a)) for a in [i * math.pi / 4 for i in range(8)]]
    return all(F.Contains(pcbnew.VECTOR2I(MM(px), MM(py))) and B.Contains(pcbnew.VECTOR2I(MM(px), MM(py)))
               for px, py in pts)
y = 101.5
while y < 219:
    x = 101.5
    while x < 189:
        if solid(x, y) and all(math.hypot(x - hx, y - hy) > 1.0 for hx, hy in holes):
            holes.append((x, y))
            v = pcbnew.PCB_VIA(board); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(gnd); board.Add(v); n += 1
            x += 2.5
        else:
            x += 0.5
    y += 1.25
print("stitching vias:", n)
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(PCB)

# targeted stitching next to GND items the DRC still reports as unconnected
for it in range(3):
    rpt = os.path.join(WORK, "drc.rpt")
    subprocess.run(["kicad-cli", "pcb", "drc", "-o", rpt, PCB], capture_output=True)
    sites = []
    for blk in open(rpt).read().split("[unconnected_items]")[1:]:
        for xs, ys, what in re.findall(r"@\(([\d.]+) mm, ([\d.]+) mm\): (Pad[^\n]*\[GND\][^\n]*)", blk[:600]):
            sites.append((float(xs), float(ys)))
    if not sites: break
    F = zf.GetFilledPolysList(pcbnew.F_Cu); B = zb.GetFilledPolysList(pcbnew.B_Cu)
    added = 0
    for sx, sy in set(sites):
        done = False
        for rr in [i * 0.25 for i in range(2, 17)]:
            for k in range(24):
                a = 2 * math.pi * k / 24; x, y = sx + rr * math.cos(a), sy + rr * math.sin(a)
                if solid(x, y, 0.45) and all(math.hypot(x - hx, y - hy) > 1.0 for hx, hy in holes):
                    holes.append((x, y))
                    v = pcbnew.PCB_VIA(board); v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                    v.SetWidth(MM(0.6)); v.SetDrill(MM(0.3)); v.SetNet(gnd); board.Add(v)
                    added += 1; done = True; break
            if done: break
    print("targeted stitching pass", it, "sites", len(set(sites)), "vias", added)
    if not added: break
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)

print("routed ->", PCB)

subprocess.run([sys.executable, os.path.join(HW, "gen", "fix_tile_pcb.py")], check=True)
