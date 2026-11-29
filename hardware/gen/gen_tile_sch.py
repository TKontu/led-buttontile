#!/usr/bin/env python3
"""Generate the Mood Board tile schematic (KiCad 9).

The tile is 48 identical cells, so the schematic is generated rather than
hand-drawn. Connectivity is made with labels / power symbols placed on pin
endpoints (no wires), which keeps the generator simple and the netlist exact.

Output: hardware/tile/tile.kicad_sch (root: power, connectors, buffer)
        hardware/tile/leds.kicad_sch (48 x SK6812MINI-E + decoupling)
        hardware/tile/keys.kicad_sch (6 x 74HC165, 48 pull-ups, 48 key pads)

Re-run after edits:  python3 hardware/gen/gen_tile_sch.py
"""
import os, re, uuid

HW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HW, "tile")
SYSLIB = "/usr/share/kicad/symbols"
LOCALLIB = os.path.join(HW, "lib", "moodboard.kicad_sym")

COLS, ROWS = 6, 8          # keys per tile: 6 columns (months) x 8 rows (days)
NS = uuid.UUID("6d6f6f64-626f-6172-642d-74696c650000")
def uid(*k): return str(uuid.uuid5(NS, "/".join(map(str, k))))

# ---------------------------------------------------------------- s-expr utils
def tokenize(s):
    return re.findall(r'"(?:[^"\\]|\\.)*"|\(|\)|[^\s()"]+', s)

def parse(s):
    toks = tokenize(s); stack = [[]]
    for t in toks:
        if t == "(": stack.append([])
        elif t == ")": x = stack.pop(); stack[-1].append(x)
        else: stack[-1].append(t)
    return stack[0][0]

def dump(x, ind=0):
    if not isinstance(x, list): return x
    if all(not isinstance(e, list) for e in x):
        return "(" + " ".join(x) + ")"
    pad = "\t" * (ind + 1)
    head = [e for e in x if not isinstance(e, list)]
    return "(" + " ".join(head) + "".join(
        "\n" + pad + dump(e, ind + 1) for e in x if isinstance(e, list)) + ")"

def grid(v, g=2.54): return round(round(v / g) * g, 2)

def q(s): return '"' + str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'
def unq(s): return s[1:-1] if s.startswith('"') else s

_libcache = {}
def lib_symbol(libname, name):
    """Return (embedded-symbol sexpr renamed lib:name, pins{number:(name,x,y)})."""
    path = LOCALLIB if libname == "moodboard" else f"{SYSLIB}/{libname}.kicad_sym"
    if path not in _libcache: _libcache[path] = parse(open(path).read())
    for e in _libcache[path]:
        if isinstance(e, list) and e[0] == "symbol" and unq(e[1]) == name:
            assert not any(isinstance(c, list) and c[0] == "extends" for c in e), name
            sym = [e[0], q(f"{libname}:{name}")] + e[2:]
            pins = {}
            def walk(n):
                for c in n:
                    if isinstance(c, list):
                        if c[0] == "pin":
                            at = next(a for a in c if isinstance(a, list) and a[0] == "at")
                            nm = unq(next(a for a in c if isinstance(a, list) and a[0] == "name")[1])
                            num = unq(next(a for a in c if isinstance(a, list) and a[0] == "number")[1])
                            pins.setdefault(num, (nm, float(at[1]), float(at[2])))
                        else: walk(c)
            walk(e)
            return sym, pins
    raise KeyError(f"{libname}:{name}")

# ----------------------------------------------------------------- sheet model
class Sheet:
    def __init__(self, name, title):
        self.name, self.title = name, title
        self.libs, self.items, self.pins = {}, [], {}
        self.path = None   # instance path, set by root

    def use(self, lib_id):
        if lib_id not in self.libs:
            sym, pins = lib_symbol(*lib_id.split(":"))
            self.libs[lib_id] = sym; self.pins[lib_id] = pins
        return self.pins[lib_id]

    def symbol(self, lib_id, ref, value, x, y, fp="", lcsc="", nets=None, dnp=False, hide_ref=False, in_bom=None):
        """Place a symbol; nets maps pin number -> net name (label at pin end)."""
        pins = self.use(lib_id)
        x, y = grid(x), grid(y)
        u = uid(self.name, ref)
        props = [("Reference", ref, 0, 2.5), ("Value", value, 0, -2.5),
                 ("Footprint", fp, 0, 0), ("Datasheet", "", 0, 0)]
        if lcsc: props.append(("LCSC", lcsc, 0, 0))
        s = ["symbol", ["lib_id", q(lib_id)], ["at", f"{x:g}", f"{y:g}", "0"], ["unit", "1"],
             ["exclude_from_sim", "no"], ["in_bom", "no" if (dnp or in_bom is False) else "yes"],
             ["on_board", "yes"], ["dnp", "yes" if dnp else "no"], ["uuid", q(u)]]
        for i, (k, v, dx, dy) in enumerate(props):
            hidden = i >= 2 or (hide_ref and i == 0)
            eff = ["effects", ["font", ["size", "1.27", "1.27"]]] + ([["hide", "yes"]] if hidden else [])
            s.append(["property", q(k), q(v), ["at", f"{x+dx:g}", f"{y-dy:g}", "0"], eff])
        for num in pins: s.append(["pin", q(num), ["uuid", q(uid(self.name, ref, "pin", num))]])
        s.append("INSTANCES")  # filled at write time (needs sheet path)
        self.items.append(("sym", s, ref))
        for num, net in (nets or {}).items():
            _, px, py = pins[num]
            self.net(net, x + px, y - py, (ref, num))
        return u

    def net(self, net, x, y, key):
        if net is None: return
        if net == "NC":
            self.items.append(("raw", ["no_connect", ["at", f"{x:g}", f"{y:g}"], ["uuid", q(uid(self.name, "nc", *key))]], None))
        elif net in ("+5V", "+3V3", "GND"):
            ref = f"#PWR_{self.name}_{key[0]}_{key[1]}"
            self.power(net, x, y, ref)
        else:
            self.items.append(("raw", ["global_label", q(net), ["shape", "bidirectional"],
                ["at", f"{x:g}", f"{y:g}", "0"], ["fields_autoplaced", "yes"],
                ["effects", ["font", ["size", "1", "1"]], ["justify", "left"]],
                ["uuid", q(uid(self.name, "gl", *key))]], None))

    def power(self, net, x, y, ref):
        lib_id = f"power:{net}"; self.use(lib_id)
        u = uid(self.name, ref)
        rot = "180" if net == "GND" else "0"
        s = ["symbol", ["lib_id", q(lib_id)], ["at", f"{x:g}", f"{y:g}", "0"], ["unit", "1"],
             ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"], ["uuid", q(u)]]
        for k, v in (("Reference", ref), ("Value", net)):
            s.append(["property", q(k), q(v), ["at", f"{x:g}", f"{y:g}", "0"],
                      ["effects", ["font", ["size", "1", "1"]], ["hide", "yes"] if k == "Reference" else ["justify", "left"]]])
        s.append(["pin", q("1"), ["uuid", q(uid(self.name, ref, "p"))]])
        s.append("INSTANCES")
        self.items.append(("sym", s, ref))

    def text(self, t, x, y, size=2):
        self.items.append(("raw", ["text", q(t), ["exclude_from_sim", "no"], ["at", f"{x:g}", f"{y:g}", "0"],
            ["effects", ["font", ["size", str(size), str(size)]], ["justify", "left"]],
            ["uuid", q(uid(self.name, "txt", t[:40], x, y))]], None))

    def render(self, project, extra=()):
        out = ["kicad_sch", ["version", "20250114"], ["generator", q("moodboard_gen")],
               ["generator_version", q("9.0")], ["uuid", q(uid(self.name, "sheet"))],
               ["paper", q("A3")], ["title_block", ["title", q(self.title)], ["company", q("Mood Board")], ["rev", q("A")]],
               ["lib_symbols"] + list(self.libs.values())]
        for kind, s, ref in self.items:
            if kind == "sym":
                s = [e for e in s if e != "INSTANCES"]
                s.append(["instances", ["project", q(project), ["path", q(self.path),
                          ["reference", q(ref)], ["unit", "1"]]]])
            out.append(s)
        out += list(extra)
        if self.name == "root":
            out.append(["sheet_instances", ["path", q("/"), ["page", q("1")]]])
            out.append(["embedded_fonts", "no"])
        else:
            out.append(["embedded_fonts", "no"])
        return dump(out) + "\n"

# ------------------------------------------------------------------ footprints
FP_R = "Resistor_SMD:R_0603_1608Metric"
FP_C = "Capacitor_SMD:C_0603_1608Metric"
FP_C0805 = "Capacitor_SMD:C_0805_2012Metric"
FP_LED = "moodboard:LED-SMD_4P-L3.2-W2.8-LS5.9_SK6812MINI-E"
FP_165 = "moodboard:SOIC-16_L9.9-W3.9-P1.27-LS6.0-BL"
FP_LDO = "moodboard:SOT-23-3_L2.9-W1.6-P1.90-LS2.8-BR"
FP_BUF = "moodboard:SOT-23-6_L2.9-W1.6-P0.95-LS2.8-BL"
FP_JST = "Connector_JST:JST_GH_SM08B-GHS-TB_1x08-1MP_P1.25mm_Horizontal"  # JST-GH, latching; PH does not fit between LED cells
FP_INJ = "moodboard:PowerInject_THT"
LCSC_JST_GH8 = "C265111"  # JST SM08B-GHS-TB, fitted by JLC
FP_KEY = "moodboard:KeyComb_Ring"   # Trellis ring pad, see gen_keycomb_fp.py

# JLC Basic parts where possible
LCSC_10K, LCSC_100N, LCSC_1U, LCSC_22U = "C25804", "C14663", "C15849", "C45783"

def key_net(c, r): return f"KEY_C{c+1}R{r+1}"

# 74HC165 blocks: chip U11..U16 reads 2 columns x 4 rows. Order = shift chain (snake):
# top-left, top-middle, top-right, bottom-right, bottom-middle, bottom-left.
BLOCKS = [(0, 0), (2, 0), (4, 0), (4, 4), (2, 4), (0, 4)]     # (first column, first row)
D_PIN = {0: "11", 1: "12", 2: "13", 3: "14", 4: "3", 5: "4", 6: "5", 7: "6"}

def block_bits(c0, r0):
    """(col, row) -> 165 input bit. Left column rows top->bottom = D7..D4 (pins 6..3),
    right column rows top->bottom = D0..D3 (pins 11..14): matches the pin order on the board."""
    m = {}
    for i in range(4):
        m[(c0, r0 + i)] = 7 - i
        m[(c0 + 1, r0 + i)] = i
    return m

# ----------------------------------------------------------------- LEDs sheet
def build_leds():
    sh = Sheet("leds", "Tile: 48 x SK6812MINI-E")
    sh.text("LED chain: serpentine by row. Row 1 left->right, row 2 right->left, ...\n"
            "Each LED regenerates the data signal. LED_DIN from J1, LED_DOUT to J2.", 20, 20)
    order = []
    for r in range(ROWS):
        cols = range(COLS) if r % 2 == 0 else reversed(range(COLS))
        order += [(c, r) for c in cols]
    for i, (c, r) in enumerate(order):
        n = i + 1
        din = "LED_DIN" if i == 0 else f"LED_D{i}"
        dout = "LED_DOUT" if i == len(order) - 1 else f"LED_D{n}"
        x = 30 + c * 60; y = 45 + r * 30
        sh.symbol("moodboard:SK6812MINI-E_C5149201", f"D{n}", "SK6812MINI-E", x, y,
                  FP_LED, "C5149201", {"3": "+5V", "1": "GND", "2": din, "4": dout})
        sh.symbol("Device:C", f"C{n}", "100n", x + 25, y, FP_C, LCSC_100N, {"1": "+5V", "2": "GND"})
    return sh

# ----------------------------------------------------------------- keys sheet
def build_keys():
    sh = Sheet("keys", "Tile: key inputs, 6 x 74HC165 @ 3.3 V")
    sh.text("Each 74HC165 reads a 2-column x 4-row block (see BLOCKS). Pressed = 0 (comb shorts input to GND).\n"
            "Left column of a block: rows 1..4 -> D7..D4. Right column: rows 1..4 -> D0..D3.\n"
            "Chain (snake): SR_DATA_IN -> U16.DS, U16.Q7 -> U15.DS ... U11.Q7 -> SR_DATA_OUT.\n"
            "Bit order on SR_DATA_OUT per tile: U11 D7..D0, U12 D7..D0, ... U16 D7..D0.", 20, 20)
    for n, (c0, r0) in enumerate(BLOCKS, start=1):
        x = 40 + (n - 1) * 62
        ds = "SR_DATA_IN" if n == len(BLOCKS) else f"SR_Q{n+1}"
        q7 = "SR_DATA_OUT" if n == 1 else f"SR_Q{n}"
        nets = {"16": "+3V3", "8": "GND", "15": "GND", "1": "SR_PL_BUF", "2": "SR_CLK_BUF",
                "10": ds, "9": q7, "7": "NC"}
        for (c, r), bit in block_bits(c0, r0).items():
            nets[D_PIN[bit]] = key_net(c, r)
        sh.symbol("moodboard:74HC165D,653", f"U{n+10}", "74HC165D", x, 55, FP_165, "C5613", nets)
        sh.symbol("Device:C", f"C{100+n}", "100n", x + 20, 40, FP_C, LCSC_100N, {"1": "+3V3", "2": "GND"})
    for c in range(COLS):
        x = 40 + c * 62
        for r in range(ROWS):
            y = 95 + r * 22
            k = c * ROWS + r + 1
            sh.symbol("Device:R", f"R{k}", "10k", x, y, FP_R, LCSC_10K, {"1": "+3V3", "2": key_net(c, r)})
            sh.symbol("Switch:SW_Push", f"SW{k}", f"C{c+1}R{r+1}", x + 25, y, FP_KEY, "",
                      {"1": key_net(c, r), "2": "GND"}, in_bom=False)
    return sh

# ------------------------------------------------------------------ root sheet
def build_root():
    sh = Sheet("root", "Mood Board tile, rev A")
    sh.path = "/" + uid("root", "sheet")
    sh.text("Tile 90 x 120 mm, 6 x 8 keys @ 15 mm. All parts on the back side.\n"
            "J1 = toward controller, J2 = toward next tile.", 20, 20)
    j_in = {"1": "+5V", "2": "+5V", "3": "GND", "4": "GND", "5": "LED_DIN",
            "6": "SR_CLK_IN", "7": "SR_PL_IN", "8": "SR_DATA_OUT"}
    j_out = {"1": "+5V", "2": "+5V", "3": "GND", "4": "GND", "5": "LED_DOUT",
             "6": "SR_CLK_BUF", "7": "SR_PL_BUF", "8": "SR_DATA_IN"}
    sh.symbol("Connector_Generic:Conn_01x08", "J1", "TILE_IN", 40, 60, FP_JST, LCSC_JST_GH8, j_in)
    sh.symbol("Connector_Generic:Conn_01x08", "J2", "TILE_OUT", 100, 60, FP_JST, LCSC_JST_GH8, j_out)
    sh.symbol("Connector_Generic:Conn_01x02", "J3", "5V_INJECT", 160, 60, FP_INJ, "", {"1": "+5V", "2": "GND"}, dnp=True)
    sh.text("J1/J2 fitted by JLC (C265111). J3 = through-hole 18 AWG power injection (hand-soldered).", 30, 85, 1.5)
    # 5 V bulk
    sh.symbol("Device:C", "C201", "22u", 40, 110, FP_C0805, LCSC_22U, {"1": "+5V", "2": "GND"})
    sh.symbol("Device:C", "C202", "22u", 60, 110, FP_C0805, LCSC_22U, {"1": "+5V", "2": "GND"})
    sh.symbol("Device:C", "C203", "22u", 80, 110, FP_C0805, LCSC_22U, {"1": "+5V", "2": "GND"})
    sh.text("5 V bulk at tile input: 3 x 22 uF 0805 (Basic) instead of one 47-100 uF.", 30, 125, 1.5)
    # LDO
    sh.symbol("moodboard:XC6206P332MR", "U1", "XC6206P332MR", 140, 110, FP_LDO, "C5446",
              {"3": "+5V", "2": "+3V3", "1": "GND"})
    sh.symbol("Device:C", "C204", "1u", 165, 110, FP_C, LCSC_1U, {"1": "+5V", "2": "GND"})
    sh.symbol("Device:C", "C205", "1u", 185, 110, FP_C, LCSC_1U, {"1": "+3V3", "2": "GND"})
    # Buffer
    sh.symbol("moodboard:SN74LVC2G17DBVR", "U2", "SN74LVC2G17", 140, 160, FP_BUF, "C10429",
              {"1": "SR_CLK_IN", "6": "SR_CLK_BUF", "3": "SR_PL_IN", "4": "SR_PL_BUF",
               "5": "+3V3", "2": "GND"})
    sh.symbol("Device:C", "C206", "100n", 165, 160, FP_C, LCSC_100N, {"1": "+3V3", "2": "GND"})
    sh.text("SR_CLK / SR_PL re-buffered for local 165s and the next tile.", 120, 180, 1.5)
    # power flags (nets come in from connectors)
    for i, net in enumerate(["+5V", "GND"]):
        lib_id = "power:PWR_FLAG"; sh.use(lib_id)
        x, y = grid(220 + i * 20), grid(60)
        s = ["symbol", ["lib_id", q(lib_id)], ["at", f"{x}", f"{y}", "0"], ["unit", "1"],
             ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"],
             ["uuid", q(uid("root", "flag", i))],
             ["property", q("Reference"), q(f"#FLG{i+1}"), ["at", f"{x}", f"{y}", "0"], ["effects", ["font", ["size", "1", "1"]], ["hide", "yes"]]],
             ["property", q("Value"), q("PWR_FLAG"), ["at", f"{x}", f"{y-3}", "0"], ["effects", ["font", ["size", "1", "1"]]]],
             ["pin", q("1"), ["uuid", q(uid("root", "flagpin", i))]], "INSTANCES"]
        sh.items.append(("sym", s, f"#FLG{i+1}"))
        sh.power(net, x, y, f"#PWR_flag{i}")
    return sh

def sheet_block(name, fname, x, y, page):
    u = uid("root", "sheetblk", name)
    return u, ["sheet", ["at", f"{x}", f"{y}"], ["size", "40", "15"], ["exclude_from_sim", "no"],
               ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"], ["fields_autoplaced", "yes"],
               ["stroke", ["width", "0.1524"], ["type", "solid"]], ["fill", ["color", "0", "0", "0", "0.0000"]],
               ["uuid", q(u)],
               ["property", q("Sheetname"), q(name), ["at", f"{x}", f"{y-0.7}", "0"],
                ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "bottom"]]],
               ["property", q("Sheetfile"), q(fname), ["at", f"{x}", f"{y+15.6}", "0"],
                ["effects", ["font", ["size", "1.27", "1.27"]], ["justify", "left", "top"]]],
               ["instances", ["project", q("tile"), ["path", q("/" + uid("root", "sheet")), ["page", q(page)]]]]]

def main():
    os.makedirs(OUT, exist_ok=True)
    root, leds, keys = build_root(), build_leds(), build_keys()
    extra = []
    for sh, fname, x, page in ((leds, "leds.kicad_sch", 220, "2"), (keys, "keys.kicad_sch", 270, "3")):
        u, blk = sheet_block(sh.name, fname, x, 110, page)
        sh.path = root.path + "/" + u
        extra.append(blk)
        open(os.path.join(OUT, fname), "w").write(sh.render("tile"))
    open(os.path.join(OUT, "tile.kicad_sch"), "w").write(root.render("tile", extra))
    print("wrote", OUT)

if __name__ == "__main__":
    main()
