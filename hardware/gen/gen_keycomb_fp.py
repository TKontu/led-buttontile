#!/usr/bin/env python3
"""Key contact footprint, copied from the Adafruit Trellis elastomer pad.

Reads pad 1 of ELAST_PAD_SQUARE_10MM_5.4MM_4X4GRID from the Trellis Eagle library,
splits the traces into the two interdigitated nets by connectivity, scales them
(SCALE) to leave room for the SK6812MINI-E hole in the centre, and writes
hardware/lib/moodboard.pretty/KeyComb_Ring.kicad_mod.
Pad 1 = inner comb (key input), pad 2 = outer comb (GND).
"""
import os, re, math
HERE = os.path.dirname(os.path.abspath(__file__))
LBR = os.path.join(HERE, "../../Adafruit_Trellis-master/Adafruit Trellis.lbr")
OUT = os.path.join(HERE, "../lib/moodboard.pretty/KeyComb_Ring.kicad_mod")
SCALE, W, CX, CY = 1.08, 0.4, -22.5, -22.5

s = open(LBR).read()
pkg = re.search(r'<package name="ELAST_PAD_SQUARE_10MM_5.4MM_4X4GRID">(.*?)</package>', s, re.S).group(1)
segs = []
for m in re.finditer(r'<wire x1="([-\d.]+)" y1="([-\d.]+)" x2="([-\d.]+)" y2="([-\d.]+)" width="0.4" layer="1"/>', pkg):
    x1, y1, x2, y2 = map(float, m.groups())
    if math.hypot(x1 - CX, y1 - CY) < 7 and math.hypot(x2 - CX, y2 - CY) < 7:
        segs.append(((round(x1 - CX, 4), round(y1 - CY, 4)), (round(x2 - CX, 4), round(y2 - CY, 4))))
# union-find on shared endpoints
par = {}
def f(a):
    while par.setdefault(a, a) != a: a = par[a]
    return a
for a, b in segs: par[f(a)] = f(b)
groups = {}
for a, b in segs: groups.setdefault(f(a), []).append((a, b))
assert len(groups) == 2, len(groups)
def rmin(g): return min(math.hypot(*p) for s_ in g for p in s_)
inner, outer = sorted(groups.values(), key=rmin)

def pad(num, g):
    # anchor: first segment start; primitives relative to anchor (KiCad Y down = -Eagle Y)
    ax, ay = g[0][0]
    ax, ay = ax * SCALE, -ay * SCALE
    prims = "".join(
        f"\n\t\t\t(gr_line (start {a[0]*SCALE-ax:.4f} {-a[1]*SCALE-ay:.4f}) (end {b[0]*SCALE-ax:.4f} {-b[1]*SCALE-ay:.4f}) (width {W}))"
        for a, b in g)
    return (f'\t(pad "{num}" smd custom (at {ax:.4f} {ay:.4f}) (size {W} {W}) (layers "F.Cu" "F.Mask")\n'
            f'\t\t(options (clearance outline) (anchor circle))\n\t\t(primitives{prims}\n\t\t)\n\t)\n')

r_mask = 3.8 * SCALE
fp = f'''(footprint "KeyComb_Ring"
	(version 20241229)
	(generator "moodboard_gen")
	(layer "F.Cu")
	(descr "Interdigitated ring contact for carbon-silicone ring, Trellis geometry x{SCALE}. LED hole in centre (from LED footprint).")
	(attr smd exclude_from_pos_files exclude_from_bom allow_soldermask_bridges)
	(property "Reference" "SW**" (at 0 -6.8 0) (layer "F.SilkS") (hide yes) (effects (font (size 0.8 0.8) (thickness 0.12))))
	(property "Value" "KeyComb_Ring" (at 0 6.8 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))
	(fp_circle (center 0 0) (end {r_mask:.3f} 0) (stroke (width {3*SCALE:.3f}) (type solid)) (fill no) (layer "F.Mask"))
	(fp_circle (center 0 0) (end 7.5 0) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))
	(fp_circle (center 0 0) (end {5.5*SCALE:.2f} 0) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))
{pad(1, inner)}{pad(2, outer)})
'''
open(OUT, "w").write(fp)
print("inner r %.2f..%.2f  outer r %.2f..%.2f  (mm, scaled, trace centre)" % (
    rmin(inner) * SCALE, max(math.hypot(*p) for s_ in inner for p in s_) * SCALE,
    rmin(outer) * SCALE, max(math.hypot(*p) for s_ in outer for p in s_) * SCALE))
