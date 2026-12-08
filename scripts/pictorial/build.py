"""SAGE pictorial wiring schematic. Run: python scripts/pictorial/build.py  (writes harness/harness_layout/
sage_pictorial_schematic.svg and .html; open the HTML in Chrome and Print > Save as PDF for the PDF).

Style follows in the style of 'Pictorial_wiring_template.pdf'.
Reads the harness data (h.json, dumped from harness/*.yaml) and the estimated cut lengths
(harness_route_lengths.csv), draws the parts as pictures, every cable with its ID pill, callouts,
legend, connector key, notes and the full wire schedule. Output: SVG + HTML (for PDF printing)."""
import json, csv, math, re, sys, datetime
from pathlib import Path
from parts import *

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent if (HERE.parent.parent / "harness").is_dir() else None
if REPO:   # inside sagewire/scripts/pictorial: read the harness YAMLs directly
    import yaml
    H = {f.name: dict(connectors=(d := yaml.safe_load(open(f, encoding="utf-8"))).get("connectors") or {},
                      cables=d.get("cables") or {}, connections=d.get("connections") or [])
         for f in sorted((REPO / "harness").glob("*.yaml"))}
    OUTDIR = REPO / "harness" / "harness_layout"
    LEN = {r["cable"]: r for r in csv.DictReader(open(OUTDIR / "harness_route_lengths.csv", encoding="utf-8"))}
else:
    H = json.load(open(sys.argv[1] if len(sys.argv) > 1 else HERE / "h.json"))
    LEN = {r["cable"]: r for r in csv.DictReader(open(sys.argv[2] if len(sys.argv) > 2 else HERE / "harness_route_lengths.csv"))}
    OUTDIR = Path(sys.argv[3]) if len(sys.argv) > 3 else HERE

CAB, CON, CONN = {}, {}, []
for f, d in H.items():
    for k, v in d["cables"].items(): CAB[k] = dict(v, file=f.replace("_system.yaml", ""))
    CON.update(d["connectors"])
    for c in d["connections"]:
        n = [list(x.keys())[0] if isinstance(x, dict) else x for x in c]
        if len(n) == 3 and n[1] != "-->": CONN.append(n)
ENDS = {w: (a, b) for a, w, b in CONN}

W, MIRROR = 2700, 2700
def mx(p): return (MIRROR - p[0], p[1])

FAM = {"pack": ("#2f6fde", "Pack, 44.4 V nominal"), "r12": ("#ef8a1f", "12 V rail"), "r5": ("#27a35a", "5 V rail"),
       "sig": ("#6b7385", "Signal"), "can": ("#8b4fd6", "CAN bus"), "eth": ("#e0457b", "Ethernet"),
       "usb": ("#1aa3b8", "USB"), "rf": ("#8a6d3b", "RF coax")}
SC = {"RD": "#d8342c", "BK": "#26292f", "YE": "#f0c419", "GN": "#2f9e4f", "BU": "#2b6fd6", "WH": "#f5f6f8",
      "OG": "#f08a24", "WHOG": ("#f5f6f8", "#f08a24"), "WHGN": ("#f5f6f8", "#2f9e4f"), "GY": "#9aa1ae"}

def gw(g):
    g = str(g or "")
    return {"10": 5.6, "16": 4.2, "18": 3.8, "22": 3.1, "24": 2.6, "26": 2.5, "28": 2.2, "30": 2.0}.get(g.split()[0] if g else "", 5.6)

# ------------------------------------------------------------------ geometry helpers
def offset_poly(p, d):
    if d == 0: return p
    out = []
    for i in range(len(p)):
        ns = []
        for a, b in ((p[i-1], p[i]) if i > 0 else (None, None), (p[i], p[i+1]) if i < len(p)-1 else (None, None)):
            if a is None: continue
            dx, dy = b[0]-a[0], b[1]-a[1]; L = math.hypot(dx, dy) or 1
            ns.append((-dy/L, dx/L))
        if len(ns) == 1: n = ns[0]; k = 1
        else:
            n = (ns[0][0]+ns[1][0], ns[0][1]+ns[1][1]); k = 1/(1+ns[0][0]*ns[1][0]+ns[0][1]*ns[1][1]+1e-9)
        out.append((p[i][0]+n[0]*d*k, p[i][1]+n[1]*d*k))
    return out

def rounded(p, r=16):
    d = f"M{p[0][0]:.1f} {p[0][1]:.1f}"
    for i in range(1, len(p)-1):
        a, b, c = p[i-1], p[i], p[i+1]
        l1, l2 = math.dist(a, b), math.dist(b, c)
        rr = min(r, l1/2, l2/2)
        if rr < 0.5: d += f" L{b[0]:.1f} {b[1]:.1f}"; continue
        p1 = (b[0]-(b[0]-a[0])/l1*rr, b[1]-(b[1]-a[1])/l1*rr); p2 = (b[0]+(c[0]-b[0])/l2*rr, b[1]+(c[1]-b[1])/l2*rr)
        d += f" L{p1[0]:.1f} {p1[1]:.1f} Q{b[0]:.1f} {b[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}"
    return d + f" L{p[-1][0]:.1f} {p[-1][1]:.1f}"

def point_at(p, t):
    L = sum(math.dist(a, b) for a, b in zip(p, p[1:])); s = L*t
    for a, b in zip(p, p[1:]):
        l = math.dist(a, b)
        if s <= l: return (a[0]+(b[0]-a[0])*s/l, a[1]+(b[1]-a[1])*s/l), abs(b[0]-a[0]) < abs(b[1]-a[1])
        s -= l
    return p[-1], False

# ------------------------------------------------------------------ drawing layers
L_PARTS, L_WIRE_THICK, L_WIRE_THIN, L_TOP, L_PILL, L_CALL = [], [], [], [], [], []
PILLS = {}          # cable id -> (x, y)
DRAWN = set()

def wire(cid, pts, colors=None, width=None, fam="sig", t=0.5, pill=True, dashed=False, label=None, pill_at=None):
    c = CAB.get(cid, {})
    colors = colors or c.get("colors") or ["GY"] * int(c.get("wirecount") or 2)
    width = width or gw(c.get("gauge"))
    n = len(colors); gap = width + 1.3
    tgt = L_WIRE_THICK if width >= 3.8 else L_WIRE_THIN
    g = []
    for i, col in enumerate(colors):
        off = (i - (n-1)/2) * gap
        d = rounded(offset_poly(pts, off), 18)
        dash = ' stroke-dasharray="14 7"' if dashed else ""
        g.append(f'<path d="{d}" fill="none" stroke="#1b1e24" stroke-width="{width+1.8:.1f}" stroke-linecap="round" stroke-linejoin="round"{dash}/>')
        cc = SC.get(col, "#9aa1ae")
        if isinstance(cc, tuple):
            g.append(f'<path d="{d}" fill="none" stroke="{cc[0]}" stroke-width="{width:.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
            g.append(f'<path d="{d}" fill="none" stroke="{cc[1]}" stroke-width="{width:.1f}" stroke-dasharray="7 7"/>')
        else:
            g.append(f'<path d="{d}" fill="none" stroke="{cc}" stroke-width="{width:.1f}" stroke-linecap="round" stroke-linejoin="round"{dash}/>')
    tgt.append(f'<g data-cable="{cid}">' + "".join(g) + "</g>")
    DRAWN.add(cid)
    if pill:
        pos, vert = (pill_at, False) if pill_at else point_at(pts, t)
        add_pill(pos[0], pos[1], label or short(cid), fam, dashed)
        PILLS[cid] = pos

def htxt(x, y, t, size=12, fill="#1d2330", w=500, anchor="middle"):
    """Text with a page-coloured halo, drawn above the wires."""
    return txt(x, y, t, size, fill, w, anchor, 'paint-order="stroke" stroke="#f4f6f9" stroke-width="5" stroke-linejoin="round"')

def short(cid): return cid.replace("W_", "").replace("_", " ")

def add_pill(x, y, s, fam, dashed=False):
    col = FAM[fam][0]; w = 9 + 7.6 * len(s)
    da = ' stroke-dasharray="4 3"' if dashed else ""
    L_PILL.append(f'<rect x="{x-w/2:.1f}" y="{y-11}" width="{w:.1f}" height="22" rx="11" fill="{col}" stroke="#fff" stroke-width="2.2"{da}/>'
                  + txt(x, y + 4.5, s, 12.5, "#fff", 800))

def callout(x, y, ids, fam, title, lines, w=380, anchor=None, dashed=False):
    """Callout box at (x, y) top-left; header pill with ids, bold title, then detail lines. Leader to anchor pill."""
    lh = 17; h = 40 + lh * len(lines) + 4
    pill_txt = ids; pw = 10 + 7.3 * len(pill_txt)
    da = ' stroke-dasharray="6 4"' if dashed else ""
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#ffffff" stroke="#c4cad6" stroke-width="1.4"{da}/>',
         f'<rect x="{x+12}" y="{y+11}" width="{pw:.1f}" height="21" rx="10.5" fill="{FAM[fam][0]}"/>',
         txt(x + 12 + pw/2, y + 26, pill_txt, 11.5, "#fff", 800),
         txt(x + 20 + pw, y + 26.5, title, 14, "#1d2330", 750, "start")]
    for i, l in enumerate(lines):
        o.append(txt(x + 14, y + 52 + i*lh, l, 12.5, "#3d4555", 500, "start"))
    if anchor:
        ax, ay = anchor
        bx = min(max(ax, x), x + w); by = min(max(ay, y), y + h)
        if x < ax < x + w: by = y if ay < y else y + h
        elif y < ay < y + h: bx = x if ax < x else x + w
        L_CALL.insert(0, f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{ax:.1f}" y2="{ay:.1f}" stroke="#4a5263" stroke-width="1.3"/>'
                         f'<circle cx="{ax:.1f}" cy="{ay:.1f}" r="3" fill="#4a5263"/>')
    L_CALL.append("".join(o))

def length_of(cid):
    r = LEN.get(cid)
    if not r or not r["est_cut_length_mm"].strip().isdigit(): return None
    return int(r["est_cut_length_mm"]) / 1000

def lens(ids):
    v = [length_of(i) for i in ids if length_of(i)]
    if not v: return "short, fit on assembly"
    lo, hi = min(v), max(v)
    return f"≈ {lo:.2f} m (est.)" if abs(hi - lo) < 0.015 else f"≈ {lo:.2f}–{hi:.2f} m (est.)"

def spec(ids):
    c = CAB[ids[0]]
    g = c.get("gauge") or "gauge TBC"
    cols = "/".join(c.get("colors") or [])
    each = " each" if len(ids) > 1 else ""
    return f"{g} × {c.get('wirecount')}{each} · {cols} · {lens(ids)}"

def ctype(cn):
    t = str(CON.get(cn, {}).get("type", "TBC"))
    t = (t.replace("Molex KK 254 3-pin housing (DuPont)", "KK 254 3-pin (DuPont)").replace(" plug housing", "")
          .replace("(three-phase leads exit the body)", "leads").replace("Molex CLIK-Mate 2.00 mm 6-pin housing", "CLIK-Mate 6-pin")
          .replace("UBEC high-current output lead ends (pre-tinned)", "UBEC HP leads").replace("UBEC input (factory leads exit the body)", "UBEC input leads")
          .replace("Bolted ring-lug terminals (3 mm bolt)", "ring lugs, 3 mm stud"))
    return t

def ends(cid):
    a, b = ENDS[cid]
    return f"{ctype(a)} → {ctype(b)}"

# ================================================================== LAYOUT
P = L_PARTS
# ---------------- top row: sensors, radio, dongles
MESH = (580, 400, 180, 104)
P.append(mesh_rider(*MESH))
for ax in (620, 720): P.append(antenna(ax, 340))
P.append(label(670, 160, "RF antennas", "2 × whip, MMCX", size=13))
P.append(airspeed(1080, 170, sub="airspeed (I2C)"))
P.append(gnss(1500, 165))
P.append(lidar(1790, 180))
P.append(a8mini(1985, 190))
for cx, nm in ((2150, "5G dongle 1"), (2310, "5G dongle 2")):
    P.append(dongle(cx, 170, nm))
    P.append(breakout(cx, 268, "USB-A F"))

# ---------------- Jetson + USB-TTL
JX, JY, JW, JH = 1000, 380, 350, 300
P.append(jetson(JX, JY, JW, JH))
P.append(label(JX + JW/2, JY - 18, "", "", size=1))
P.append(port_rj45(JX, 440, "left") + txt(JX - 40, 428, "ETH 2", 9, "#5a6375", 700, "end"))
P.append(port_usb(JX, 620, "left") + txt(JX - 4, 670, "USB-A 3 (2.0)", 9, "#5a6375", 700, "end"))
P.append(port_rj45(JX + JW, 430) + txt(JX + JW + 40, 418, "ETH", 9, "#5a6375", 700, "start"))
P.append(port_usb(JX + JW, 480) + port_usb(JX + JW, 525))
P.append(txt(JX + JW + 6, 552, "USB-A 1 · 2", 9, "#5a6375", 700, "start"))
P.append(breakout(1408, 480, "USB-A M", False) + breakout(1408, 525, "USB-A M", False))
P.append(f'<rect x="{1260}" y="{680}" width="56" height="12" rx="2" fill="#d9a441" stroke="#7a5a15"/>' + txt(1288, 708, "DC pads", 9, "#5a6375", 700))
P.append(usb_ttl(830, 600, 118, 40))
P.append(f'<rect x="948" y="610" width="40" height="20" rx="2" fill="#c9ced8" stroke="#6a7385"/>')
P.append(txt(889, 586, "USB-TTL · not in CAD", 10, "#5a6375", 600))

# ---------------- Cube + CAN splitter
CX, CY, CW, CH = 1110, 830, 470, 240
P.append(cube(CX, CY, CW, CH))
top_ports = {"TELEM1": 1150, "TELEM2": 1200, "GPS1": 1330, "I2C2": 1450, "CAN1": 1500, "GPS2": 1550}
for k, x in top_ports.items():
    P.append(gh(x, CY, 6 if k in ("TELEM1", "TELEM2", "GPS1", "GPS2") else 4) + txt(x + (-6 if k == "I2C2" else 6 if k == "CAN1" else 0), CY + 22, k, 8.5, "#e9ecf2", 700))
MAINX = {i: 1200 + (i-1)*20 for i in range(1, 7)}
AUXX = {i: 1350 + (i-1)*20 for i in range(1, 6)}
P.append(servo_rail(1200, CY + CH, 6, False) + txt(1250, CY + CH - 14, "MAIN OUT 1–6", 8.5, "#e9ecf2", 700))
P.append(servo_rail(1350, CY + CH, 5, False) + txt(1390, CY + CH - 14, "AUX OUT 1–5", 8.5, "#e9ecf2", 700))
P.append(f'<rect x="1132" y="{CY+CH-8}" width="40" height="14" rx="2" fill="#f4f4f4" stroke="#777"/>' + txt(1152, CY + CH - 14, "POWER1", 8.5, "#e9ecf2", 700))
P.append(gh(CX + CW, 1000, 4) + txt(CX + CW - 8, 990, "CAN2", 8.5, "#e9ecf2", 700, "end"))
SPL = (1700, 960, 150, 58)
P.append(can_splitter(*SPL))
SPX = {i: SPL[0] + 18 + (i-1)*28.5 for i in range(1, 6)}
P.append(txt(1775, 944, "CAN splitter · not in CAD", 10, "#5a6375", 600))

# ---------------- PDB, UBECs, switch, forward ESC, batteries, pusher
PX, PY, PW, PH = 1235, 1400, 230, 250
LEFT, RIGHT = ("3", "2", "6", "8"), ("1", "4", "7", "5")
P.append(pdb(PX, PY, PW, PH, LEFT, RIGHT))
PADY = {lab: PY + 40 + i*50 for i, lab in enumerate(LEFT)}; PADY.update({lab: PY + 40 + i*50 for i, lab in enumerate(RIGHT)})
PADX = {lab: PX + 14 for lab in LEFT}; PADX.update({lab: PX + PW - 14 for lab in RIGHT})
P.append(ubec(1640, 1560, 170, 96, "12 V"))
P.append(ubec(890, 1560, 170, 96, "5 V", dashed=True))
P.append(txt(975, 1546, "not in CAD", 10.5, "#5a6375", 700))
P.append(servo_rail(1822, 1572, 5, True) + "".join(txt(1838, 1576 + i*18, s, 8, "#5a6375", 700, "start") for i, s in enumerate(("1 SRV", "2 SRV", "3 SRV", "4 SRV", "5 CAM"))))
P.append(servo_rail(878, 1572, 6, True) + "".join(txt(862, 1576 + i*18, s, 8, "#5a6375", 700, "end") for i, s in enumerate(("1 LED", "2 LED", "3 LED", "4 LED", "5 LED", "6 LED"))))
P.append(pushbutton(1075, 1335))
FE = (1640, 1770, 170, 78)
P.append(apd_esc(*FE, name="Pusher ESC", flip=True))
P.append(cap(1662, 1748, 34, 18) + cap(1686, 1748, 34, 18))
P.append(battery(1110, 1900, 230, 150, "12S Li-ion · fwd pack", "25 Ah", "44.4 V nom · 50.4 V full · 1.11 kWh"))
P.append(battery(1360, 1900, 230, 150, "12S Li-ion · aft pack", "25 Ah", "44.4 V nom · 50.4 V full · 1.11 kWh"))
for bx0 in (1165, 1415):   # Molex 3P+15S+3P battery connector board (PDB side) in the bay receptacle
    P.append(molex_board(bx0, 1868, 120, 26, [(bx0 + 14 + i*13, 1881) for i in (0, 1, 2)] + [(bx0 + 68 + i*13, 1881) for i in (0, 1, 2)]))
P.append(txt(1350, 2085, "2 packs in parallel (12S 2P) at J2 · top-loaded cartridges, fwd and aft of the payload bay", 12, "#5a6375", 600))
P.append(txt(1350, 2103, "Molex 3P+15S+3P battery connector: M 2195620023 on the PDB-side board · balance pins not wired yet", 11, "#5a6375", 600))
P.append(cap(1505, 1700, 40, 20, "220 µF 100 V"))
P.append(motor(1350, 2330, 70, 0, "Pusher motor", "VT4130 300 KV · APC 18×10E"))
P.append(f'<rect x="1100" y="2378" width="500" height="10" rx="5" fill="#cfd5df" stroke="#9aa3b3"/>')

# ---------------- wings (left drawn, right mirrored)
def wing_side(s):
    sd = "L" if s < 0 else "R"
    fr, rr = ("3", "2") if sd == "L" else ("1", "4")
    M = (lambda p: p) if s < 0 else mx
    o = []
    cx = lambda x: x if s < 0 else MIRROR - x
    bx = lambda x, w: x if s < 0 else MIRROR - x - w     # left edge of a box, mirrored
    # wing root: one Molex EXTreme Guardian HD 2P+30S+2P per wing, on a small PCB each side
    o.append(f'<line x1="{cx(656)}" y1="1060" x2="{cx(656)}" y2="1440" stroke="#8a93a6" stroke-width="2" stroke-dasharray="10 7"/>')
    o.append(txt(cx(656), 1048, f"{'LEFT' if sd=='L' else 'RIGHT'} WING ROOT", 11, "#5a6375", 800))
    o.append(molex_board(bx(632, 48), 1128, 48, 260, [(cx(656), y) for y in (1282, 1298, 1352, 1368)], vertical=True))
    o.append(molex_grid(cx(656) - 10.5, 1142, 4, 13, 7, 8))
    L_TOP.append(htxt(cx(656), 1408, "Molex 34p (2P+30S+2P)", 10, "#3d4555", 700))
    L_TOP.append(htxt(cx(656), 1424, "M 2195620027 | F 2195640027" if s < 0 else "F 2195640027 | M 2195620027", 9, "#5a6375", 600))
    # ESCs
    for y, mot in ((800, fr), (1640, rr)):
        x = 330 if s < 0 else MIRROR - 330 - 170
        o.append(apd_esc(x, y, 170, 78, f"ESC VTOL{mot}", flip=(s > 0)))
        px = cx(468)
        o.append(cap(px - 12, y - 20, 30, 16) + cap(px + 12, y - 20, 30, 16))
    o.append(motor(cx(250), 470, 104, 230, f"VTOL{fr} · {'front left' if sd=='L' else 'front right'}", "VT8020 PRO 120 KV"))
    o.append(motor(cx(250), 1990, 104, 230, f"VTOL{rr} · {'rear left' if sd=='L' else 'rear right'}", "VT8020 PRO 120 KV"))
    o.append(strobe_round(cx(110), 300, f"LED {sd}1", "StrobeIT, fwd mount"))
    o.append(strobe_round(cx(110), 2160, f"LED {sd}2", "StrobeIT, aft mount"))
    o.append(strobe_pro(cx(110), 1180, f"LED {sd}T", "StrobeIT-Pro, winglet"))
    o.append(servo(cx(260), 1330, f"Servo {sd}1", "Z1500-12V · aileron"))
    o.append(servo(cx(560), 2250, f"Servo {sd}2", "Z1500-12V · ruddervator"))
    # boom joints: Molex 3P+15S on a small PCB each side; wing / ESC side below (front) or above (rear)
    for y0, w, nm in ((660, 190, "FRONT"), (1775, 210, "REAR")):
        o.append(molex_board(bx(155, w), y0, w, 40, [(cx(x), y0 + 20) for x in (220, 250, 280)]))
        o.append(molex_grid(cx(296) if s < 0 else cx(296) - 48, y0 + 11, 5, 3, 12 if w > 200 else 7, 9))
        o.append(f'<line x1="{cx(150)}" y1="{y0+20}" x2="{cx(160 + w)}" y2="{y0+20}" stroke="#e8ecf2" stroke-width="1.2" stroke-dasharray="4 3"/>')
        tx, an = (cx(150 + w + 14), "start" if s < 0 else "end")
        L_TOP.append(htxt(tx, y0 - 10 if y0 < 1000 else y0 + 56, f"{nm} BOOM JOINT · Molex 18p", 10, "#3d4555", 800, an))
        L_TOP.append(htxt(tx, y0 + 5 if y0 < 1000 else y0 + 71, "F 2195640013 wing / M 2195620013 boom", 9, "#5a6375", 600, an))
    return "".join(o)
P.append(wing_side(-1)); P.append(wing_side(1))

# ================================================================== WIRES
def S(p, s):  # mirror path for the right side
    return p if s < 0 else [mx(q) for q in p]

# --- fuselage side of each wing root: fan into the Molex wing-root board at x 680 (y 1140..1222)
def fus_split_paths(s):
    sd = "L" if s < 0 else "R"
    out = {}
    endx = 680 if s < 0 else MIRROR - 680
    lane_x = lambda k: (722 + k*6) if s < 0 else MIRROR - (722 + k*6)
    yend = lambda k: 1140 + k*7
    if sd == "L": cube = [("W_ACT_57", MAINX[1]), ("W_ACT_58", MAINX[2]), ("W_ACT_59", MAINX[3]), ("W_ACT_54", AUXX[3]), ("W_ACT_53", AUXX[2])]
    else: cube = [("W_ACT_60", MAINX[4]), ("W_ACT_61", MAINX[5]), ("W_ACT_62", MAINX[6]), ("W_ACT_52", AUXX[1]), ("W_ACT_55", AUXX[4])]
    k = 0
    for i, (cid, x) in enumerate(cube):
        yl = 1098 + i*7 if s < 0 else 1098 + (4-i)*7
        out[cid] = [(x, CY + CH), (x, yl), (lane_x(k), yl), (lane_x(k), yend(k)), (endx, yend(k))]; k += 1
    spl = [("W_ACT_28", 2), ("W_ACT_29", 3)] if sd == "L" else [("W_ACT_30", 4), ("W_ACT_31", 5)]
    for i, (cid, p) in enumerate(spl):
        yl = 1140 + i*8 if s < 0 else 1148 - i*8
        out[cid] = [(SPX[p], SPL[1] + SPL[3]), (SPX[p], yl + 8 if s < 0 else yl), (lane_x(k), yl + 8 if s < 0 else yl), (lane_x(k), yend(k)), (endx, yend(k))]; k += 1
    # 5 V LED feeds from the UBEC 5 V rail (left)
    leds = [("W_ACT_46", 1), ("W_ACT_47", 2), ("W_ACT_48", 3)] if sd == "L" else [("W_ACT_49", 4), ("W_ACT_50", 5), ("W_ACT_51", 6)]
    for i, (cid, port) in enumerate(leds):
        py = 1572 + (port-1)*18
        if s < 0:
            out[cid] = [(878, py), (lane_x(k), py), (lane_x(k), yend(k)), (endx, yend(k))]
        else:
            yl = 1712 + i*8
            out[cid] = [(878, py), (850 - i*7, py), (850 - i*7, yl), (lane_x(k), yl), (lane_x(k), yend(k)), (endx, yend(k))]
        k += 1
    srv = [("W_ACT_42", 1), ("W_ACT_43", 2)] if sd == "L" else [("W_ACT_44", 3), ("W_ACT_45", 4)]
    for i, (cid, port) in enumerate(srv):
        py = 1572 + (port-1)*18
        if s > 0:
            out[cid] = [(1822, py), (lane_x(k), py), (lane_x(k), yend(k)), (endx, yend(k))]
        else:
            yl = 1690 + i*8
            out[cid] = [(1822, py), (1860 + i*7, py), (1860 + i*7, yl), (lane_x(k), yl), (lane_x(k), yend(k)), (endx, yend(k))]
        k += 1
    return out

FAMOF = {}
PILLPOS = {}
def _pp():
    L = [("W_ACT_57",1040,1098),("W_ACT_58",970,1105),("W_ACT_59",900,1112),("W_ACT_54",1110,1119),("W_ACT_53",830,1126),("W_ACT_28",1040,1148),("W_ACT_29",960,1148)]
    R = [("W_ACT_60",1660,1126),("W_ACT_61",1730,1119),("W_ACT_62",1800,1112),("W_ACT_52",1590,1105),("W_ACT_55",1870,1098),("W_ACT_30",1800,1148),("W_ACT_31",1890,1140)]
    for cid,x,y in L+R: PILLPOS[cid]=(x,y)
    for i,(cid,x) in enumerate((("W_ACT_46",845),("W_ACT_47",800),("W_ACT_48",845))): PILLPOS[cid]=(x,1572+i*18)
    for i,cid in enumerate(("W_ACT_49","W_ACT_50","W_ACT_51")): PILLPOS[cid]=(1150+i*95, 1712+i*8)
    for i,cid in enumerate(("W_ACT_42","W_ACT_43")): PILLPOS[cid]=(1000+i*120, 1690+i*8)
    for i,cid in enumerate(("W_ACT_44","W_ACT_45")): PILLPOS[cid]=(1935-i*0, 1590+i*18) if False else (1950, 1608+i*20)
_pp()
for s in (-1, 1):
    for cid, p in fus_split_paths(s).items():
        n = CAB[cid]["notes"].lower()
        fam = "can" if "can_h" in n else "r12" if "12 v" in n else "r5" if "5 v ubec" in n else "sig"
        FAMOF[cid] = fam
        wire(cid, p, fam=fam, pill_at=PILLPOS.get(cid))

# --- wing side: wing-root board -> consumers / boom boards; power pads -> ESC; ESC -> boom board -> motor; caps
def wing_paths(s):
    sd = "L" if s < 0 else "R"
    fr, rr = ("3", "2") if sd == "L" else ("1", "4")
    ids = {"L": dict(s1p="W_ACT_10", s1c="W_ACT_11", s2p="W_ACT_12", s2c="W_ACT_13", l1="W_ACT_14", l2="W_ACT_15", lt="W_ACT_16", e1="W_ACT_17", e2="W_ACT_18",
                     xf="W_ACT_03", xr="W_ACT_02", pf="W_ACT_07", pr="W_ACT_06", caps=("W_ACT_36", "W_ACT_37", "W_ACT_34", "W_ACT_35"),
                     mf="W_ACT_63", mr="W_ACT_64", b_l1="W_ACT_67", b_l2="W_ACT_68", b_s2p="W_ACT_69", b_s2c="W_ACT_70"),
           "R": dict(s1p="W_ACT_19", s1c="W_ACT_20", s2p="W_ACT_21", s2c="W_ACT_22", l1="W_ACT_23", l2="W_ACT_24", lt="W_ACT_25", e1="W_ACT_26", e2="W_ACT_27",
                     xf="W_ACT_01", xr="W_ACT_04", pf="W_ACT_05", pr="W_ACT_08", caps=("W_ACT_32", "W_ACT_33", "W_ACT_38", "W_ACT_39"),
                     mf="W_ACT_65", mr="W_ACT_66", b_l1="W_ACT_71", b_l2="W_ACT_72", b_s2p="W_ACT_73", b_s2c="W_ACT_74")}[sd]
    st = 630
    paths = [
        (ids["l1"], [(st, 1146), (552, 1146), (552, 730), (320, 730), (320, 700)], "r5", .45),
        (ids["e1"], [(st, 1156), (538, 1156), (538, 905), (415, 905), (415, 878)], "sig", .62),
        (ids["lt"], [(st, 1172), (134, 1172)], "r5", .45),
        (ids["s1p"], [(st, 1184), (490, 1184), (490, 1324), (322, 1324)], "r12", .78),
        (ids["s1c"], [(st, 1194), (498, 1194), (498, 1336), (322, 1336)], "can", .9),
        (ids["e2"], [(st, 1204), (552, 1204), (552, 1728), (415, 1728), (415, 1718)], "sig", .55),
        (ids["l2"], [(st, 1214), (572, 1214), (572, 1742), (300, 1742), (300, 1775)], "r5", .55),
        (ids["s2p"], [(st, 1224), (602, 1224), (602, 1750), (325, 1750), (325, 1775)], "r12", .62),
        (ids["s2c"], [(st, 1232), (612, 1232), (612, 1758), (345, 1758), (345, 1775)], "can", .7),
        # boom side of the boom joints (Dec 2026)
        (ids["b_l1"], [(180, 660), (180, 620), (60, 620), (60, 300), (88, 300)], "r5", .55),
        (ids["b_l2"], [(180, 1815), (180, 1850), (60, 1850), (60, 2160), (88, 2160)], "r5", .55),
        (ids["b_s2p"], [(325, 1815), (325, 1872), (602, 1872), (602, 2216)], "r12", .62),
        (ids["b_s2c"], [(345, 1815), (345, 1862), (612, 1862), (612, 2216)], "can", .45),
    ]
    for cid, p, fam, t in paths:
        FAMOF[cid] = fam; wire(cid, S(p, s), fam=fam, t=t)
    # wing-root power pads -> ESC battery pads (power end of the ESC at x 490)
    for cid, y, ye in ((ids["xf"], 1290, 824), (ids["xr"], 1360, 1694)):
        p = [(632, y), (515 if y == 1290 else 522, y), (515 if y == 1290 else 522, ye), (490, ye)]
        FAMOF[cid] = "pack"; wire(cid, S(p, s), fam="pack", t=.35)
    # phases ESC -> motor
    FAMOF[ids["pf"]] = FAMOF[ids["pr"]] = FAMOF[ids["mf"]] = FAMOF[ids["mr"]] = "pack"
    wire(ids["pf"], S([(340, 839), (250, 839), (250, 700)], s), fam="pack", t=.7)
    wire(ids["pr"], S([(340, 1679), (250, 1679), (250, 1775)], s), fam="pack", t=.75)
    wire(ids["mf"], S([(250, 660), (250, 574)], s), fam="pack", t=.2)
    wire(ids["mr"], S([(250, 1815), (250, 1886)], s), fam="pack", t=.5)
    # caps (soldered on the ESC capacitor pads): shown as pictures; pill only
    for (cid1, cid2), y in ((ids["caps"][:2], 800), (ids["caps"][2:], 1640)):
        FAMOF[cid1] = FAMOF[cid2] = "pack"; DRAWN.update((cid1, cid2))
        px = 468 if s < 0 else MIRROR - 468
        add_pill(px, y - 52, f"{short(cid1)[4:]}–{short(cid2)[4:]}", "pack")
        PILLS[cid1] = (px, y - 52)
for s in (-1, 1): wing_paths(s)

# --- PDB pads: to the wing-root power pads, UBECs, pusher ESC
def pad(lab, sign): return (PADX[lab], PADY[lab])
for cid, lab, y, xt in (("W_PWR_07", "3", 1290, 680), ("W_PWR_06", "2", 1360, 680)):
    x0, y0 = pad(lab, -1)
    p = [(x0, y0), (790 if lab == "3" else 806, y0), (790 if lab == "3" else 806, y), (xt, y)]
    FAMOF[cid] = "pack"; wire(cid, p, fam="pack", t=.4)
for cid, lab, y in (("W_PWR_05", "1", 1290), ("W_PWR_08", "4", 1360)):
    x0, y0 = pad(lab, 1)
    p = [(x0, y0), (1910 if lab == "1" else 1894, y0), (1910 if lab == "1" else 1894, y), (MIRROR - 680, y)]
    FAMOF[cid] = "pack"; wire(cid, p, fam="pack", t=.4)
x0, y0 = pad("7", 1); wire("W_PWR_01", [(x0, y0), (1580, y0), (1580, 1585), (1640, 1585)], fam="pack", t=.55); FAMOF["W_PWR_01"] = "pack"
x0, y0 = pad("8", -1); wire("W_PWR_02", [(x0, y0), (1100, y0), (1100, 1600), (1060, 1600)], fam="pack", t=.5); FAMOF["W_PWR_02"] = "pack"
x0, y0 = pad("5", 1); wire("W_PWR_09", [(x0, y0), (1556, y0), (1556, 1794), (1650, 1794)], fam="pack", t=.6); FAMOF["W_PWR_09"] = "pack"
FAMOF["W_PWR_04"] = "pack"
wire("W_PWR_04", [(1390, PY + PH - 28), (1390, 1700), (1495, 1700)], fam="pack", t=.75, width=2.6)
# battery connector boards -> J2 (W_PWR_10 fwd pack, W_PWR_11 aft pack); red to B+, black to B-
for cid, (xp, xn), px in (("W_PWR_10", (1205, 1245), 1185), ("W_PWR_11", (1455, 1495), 1515)):
    FAMOF[cid] = "pack"
    wire(cid, [(xp, 1868), (xp, 1800), (PX + PW/2 - 40, 1800), (PX + PW/2 - 40, PY + PH - 28)], colors=["RD"], width=6.0, fam="pack", pill=False)
    wire(cid, [(xn, 1868), (xn, 1820), (PX + PW/2 + 40, 1820), (PX + PW/2 + 40, PY + PH - 28)], colors=["BK"], width=6.0, fam="pack", pill=False)
    add_pill(px, 1846, short(cid), "pack"); PILLS[cid] = (px, 1846)
# pusher ESC phases + caps
FAMOF["W_ACT_09"] = "pack"
wire("W_ACT_09", [(1800, 1809), (1880, 1809), (1880, 2330), (1420, 2330)], fam="pack", t=.55)
FAMOF["W_ACT_40"] = FAMOF["W_ACT_41"] = "pack"; DRAWN.update(("W_ACT_40", "W_ACT_41"))
add_pill(1674, 1712, "ACT 40–41", "pack"); PILLS["W_ACT_40"] = (1674, 1712)

# --- flight controller and sensors
FAMOF.update({"W_FC_01": "r5", "W_FC_02": "can", "W_FC_03": "sig", "W_FC_04": "sig", "W_FC_05": "can", "W_PWR_03": "sig", "W_ACT_56": "sig"})
wire("W_FC_01", [(1387, PY - 12), (1387, 1340), (1152, 1340), (1152, CY + CH)], fam="r5", t=.42)
wire("W_PWR_03", [(1308, PY - 12), (1308, 1365), (1111, 1365), (1111, 1345)], fam="sig", t=.5)
wire("W_FC_02", [(1500, CY - 6), (1500, 227)], fam="can", pill_at=(1500, 262))
wire("W_FC_03", [(1450, CY - 6), (1450, 330), (1080, 330), (1080, 198)], fam="sig", pill_at=(1300, 330))
wire("W_FC_04", [(1550, CY - 6), (1550, 300), (1790, 300), (1790, 214)], fam="sig", t=.22)
wire("W_FC_05", [(CX + CW + 8, 1000), (1640, 1000), (1640, 1050), (SPX[1], 1050), (SPX[1], SPL[1] + SPL[3])], fam="can", t=.25)
wire("W_ACT_56", [(AUXX[5], CY + CH), (AUXX[5], 1130), (1606, 1130), (1606, 1866), (1725, 1866), (1725, 1848)], fam="sig", t=.32)
FAMOF["W_ACT_56"] = "sig"

# --- companion computer, camera, network, RF
FAMOF.update({"W_CEL_06": "r12", "W_CEL_08": "r12", "W_CEL_07": "r12", "W_CEL_04": "r12", "W_CEL_01": "eth", "W_CEL_02": "usb", "W_CEL_03": "usb",
              "W_CEL_05": "sig", "W_RF_01": "sig", "W_RF_02": "eth", "W_RF_03": "r5"})
# 12 V HP -> XT30 pair -> Jetson DC pads
wire("W_CEL_06", [(1700, 1560), (1700, 1280), (1660, 1280), (1660, 730), (1470, 730)], fam="r12", t=.5)
P.append(f'<g>{xt90(1452, 730, True, True)}{xt90(1426, 730, True, True)}</g>' + txt(1439, 754, "XT30U pair", 9, "#5a6375", 700))
wire("W_CEL_08", [(1410, 730), (1288, 730), (1288, 692)], fam="r12", t=.4)
# 12 V servo port 5 -> camera XT30 -> A8 power
wire("W_CEL_07", [(1822, 1644), (1900, 1644), (1900, 330)], fam="r12", pill_at=(1900, 905))
P.append(xt90(1900, 312, False, True) + xt90(1900, 290, False, True) + txt(1876, 300, "XT30U", 9, "#5a6375", 700, "end"))
wire("W_CEL_04", [(1900, 278), (1900, 262), (2000, 262), (2000, 244)], fam="r12", pill_at=(1850, 262))
# camera Ethernet (supplied cable, RJ45) -> Jetson ETH
wire("W_CEL_01", [(1968, 244), (1968, 270), (1940, 270), (1940, 430), (1384, 430)], fam="eth", t=.35)
P.append(rj45plug(1400, 430))
# dongle USB extensions
wire("W_CEL_02", [(2150, 284), (2150, 480), (1434, 480)], fam="usb", t=.2)
wire("W_CEL_03", [(2310, 284), (2310, 525), (1434, 525)], fam="usb", t=.15)
# TELEM2 -> USB-TTL (plugged into Jetson USB 3)
wire("W_CEL_05", [(1200, CY - 6), (1200, 760), (889, 760), (889, 640)], fam="sig", t=.55)
# TELEM1 -> Mesh P3; Mesh P2 -> RJ45 -> Jetson ETH2; 5 V HP -> Mesh P4
wire("W_RF_01", [(1150, CY - 6), (1150, 790), (640, 790), (640, MESH[1] + MESH[3])], fam="sig", t=.3)
wire("W_RF_02", [(MESH[0] + MESH[2], 445), (950, 445)], fam="eth", pill_at=(768, 445))
P.append(rj45plug(958, 445))
wire("W_RF_03", [(975, 1560), (975, 1520), (800, 1520), (800, 560), (712, 560), (712, MESH[1] + MESH[3])], fam="r5", t=.5)
# antennas (MMCX coax, not in the harness: TBC)
for ax in (620, 720):
    wire("ANT", [(ax, 340), (ax, MESH[1] - 6)], colors=["GY"], width=4, fam="rf", pill=False, dashed=True)
add_pill(670, 372, "ANT 0·1", "rf", dashed=True); PILLS["ANT"] = (670, 372)
FAMOF["ANT"] = "rf"

# --- ESC telemetry: five T wires joined at one splice, one wire to the Cube GPS1 RX
SPX0, SPY0 = 1330, 772
P.append(f'<rect x="{SPX0-22}" y="{SPY0-9}" width="44" height="18" rx="6" fill="#3d4555" stroke="#1b1e24" stroke-width="1.3"/>'
         + f'<rect x="{SPX0-16}" y="{SPY0-4}" width="32" height="8" rx="3" fill="#c9a24a"/>' + txt(SPX0 - 30, SPY0 - 14, "telemetry splice", 10, "#3d4555", 700, "end"))
for k, cid in enumerate(("W_TLM_01", "W_TLM_02")):
    FAMOF[cid] = "sig"
    wire(cid, [(690 + 8*k, 1130), (690 + 8*k, 806 + 8*k), (1296 - 8*k, 806 + 8*k), (1296 - 8*k, SPY0), (SPX0 - 22, SPY0)], fam="sig", pill_at=((1080, 760)[k], 806 + 8*k))
for k, cid in enumerate(("W_TLM_03", "W_TLM_04")):
    FAMOF[cid] = "sig"
    wire(cid, [(MIRROR - 690 - 8*k, 1130), (MIRROR - 690 - 8*k, 806 + 8*k), (1364 + 8*k, 806 + 8*k), (1364 + 8*k, SPY0), (SPX0 + 22, SPY0)], fam="sig", pill_at=((1985, 1420)[k], 806 + 8*k))
FAMOF["W_TLM_05"] = FAMOF["W_TLM_06"] = "sig"
wire("W_TLM_05", [(1705, 1848), (1705, 1888), (1592, 1888), (1592, 830), (1382, 830), (1382, SPY0), (SPX0 + 22, SPY0)], fam="sig", pill_at=(1592, 1300))
wire("W_TLM_06", [(SPX0, SPY0 + 9), (SPX0, CY - 6)], fam="sig", pill_at=(SPX0 + 40, 798))

# ================================================================== CALLOUTS (on the drawing)
def C(x, y, ids, title, lines, anchor_id, fam=None, w=380, dashed=False):
    ids_list = ids if isinstance(ids, list) else [ids]
    fam = fam or FAMOF.get(ids_list[0], "sig")
    pill = " · ".join(short(i) for i in ids_list) if len(ids_list) <= 2 else f"{short(ids_list[0])}–{short(ids_list[-1])[4:]}"
    callout(x, y, pill, fam, title, lines, w, PILLS.get(anchor_id), dashed)

C(40, 40, ["W_RF_01"], "Cube TELEM1 to Mesh Rider P3", [spec(["W_RF_01"]), "JST GH 6-pin at the Cube → JST GH 4-pin (port 3)", "UART: Cube TX → radio RX, RESET left empty"], "W_RF_01")
C(40, 140, ["W_RF_03"], "5 V UBEC HP leads to Mesh Rider P4", [spec(["W_RF_03"]), "Pre-tinned UBEC leads → JST GH 6-pin, all 6 pins", "Radio is the only load on the 5 V HP output"], "W_RF_03", w=400)
C(560, 40, ["W_RF_02"], "Mesh Rider P2 to Jetson ETH 2", [spec(["W_RF_02"]), "JST GH 4-pin → RJ45 plug, crossover pairs"], "W_RF_02", w=360)
C(1165, 20, ["W_FC_02"], "Cube CAN1 to GNSS", [spec(["W_FC_02"]), "JST GH 4-pin · GNSS is the CAN1 end: CAN_TERM=1"], "W_FC_02", w=330)
C(778, 176, ["W_FC_03"], "I2C2 to airspeed", ["26 AWG × 4 · " + lens(["W_FC_03"]), "5 V / SCL / SDA / GND, keep short", "JST GH 4-pin · sensor pins TBC"], "W_FC_03", w=248)
C(1900, 538, ["W_CEL_02", "W_CEL_03"], "5G dongle USB extensions", [spec(["W_CEL_02"]), "USB-A F → USB-A M breakout boards", "VBUS from the Jetson jack, ≈ 2 A each"], "W_CEL_03", w=300)
C(1580, 314, ["W_CEL_01"], "SIYI A8 mini to Jetson ETH", ["Supplied SIYI cable · 4 wires, 10/100", "9-pin housing → RJ45 plug, crossover"], "W_CEL_01", w=305)
C(2400, 880, ["W_CEL_07", "W_CEL_04"], "Port 5 to A8 power", ["22 AWG × 2 RD/BK · " + lens(["W_CEL_07"]), "KK 3-pin → XT30U F | M → A8 4-pin", "S not wired · ≈ 1 A peak"], "W_CEL_07", w=290)
C(1605, 846, ["W_CEL_06", "W_CEL_08"], "UBEC 12 V HP to Jetson", ["16 AWG × 2 YE/BK → XT30U →", "18 AWG × 2 RD/BK pigtail on DC pads", "≈ 4.8 A worst case (25 W module)"], "W_CEL_06", w=285)
C(1190, 1162, ["W_TLM_06"], "ESC telemetry to Cube GPS1 RX", ["5 × T wire (TLM 01–05) → splice → 1 wire (TLM 06)", "26 AWG YE · RX pin only · SERIAL3_PROTOCOL 16", "Cube polls one ESC at a time over DShot"], "W_TLM_05", w=380)
C(560, 880, ["W_CEL_05"], "Cube TELEM2 to USB-TTL", [spec(["W_CEL_05"]), "JST GH 6-pin → 3-pin TTL header, 3.3 V logic", "Converter plugs straight into Jetson USB-A 3"], "W_CEL_05", w=400)
C(40, 1440, ["W_ACT_10", "W_ACT_11"], "Wing root to servo L1 (power + CAN)", ["26 AWG × 2 RD/BK + 26 AWG × 2 YE/GN", "M5 4-pin male plug at the servo lead · " + lens(["W_ACT_10"])], "W_ACT_11", w=400)
C(MIRROR - 440, 1440, ["W_ACT_19", "W_ACT_20"], "Wing root to servo R1 (power + CAN)", ["26 AWG × 2 RD/BK + 26 AWG × 2 YE/GN", "M5 4-pin male plug at the servo lead · " + lens(["W_ACT_19"])], "W_ACT_20", w=400)
C(10, 1000, ["W_ACT_16"], "Wing root to winglet LED", [spec(["W_ACT_16"]), "Soldered to the StrobeIT-Pro pads"], "W_ACT_16", w=340)
C(2350, 1000, ["W_ACT_25"], "Wing root to winglet LED", [spec(["W_ACT_25"]), "Soldered to the StrobeIT-Pro pads"], "W_ACT_25", w=340)
C(40, 2340, ["W_ACT_69", "W_ACT_70"], "Rear-boom board to servo L2 (ruddervator)", ["26 AWG × 2 RD/BK + 26 AWG × 2 YE/GN · " + lens(["W_ACT_69"]), "Wing side: ACT 12 · 13 wing root → rear-boom board", "Boom side: board → M5 4-pin at the servo"], "W_ACT_70", w=470)
C(MIRROR - 510, 2340, ["W_ACT_73", "W_ACT_74"], "Rear-boom board to servo R2 (ruddervator)", ["26 AWG × 2 RD/BK + 26 AWG × 2 YE/GN · " + lens(["W_ACT_73"]), "Wing side: ACT 21 · 22 wing root → rear-boom board", "Boom side: board → M5 4-pin at the servo"], "W_ACT_74", w=470)
C(700, 1960, ["W_ACT_02", "W_ACT_03"], "Wing-root power pads to ESC battery pads", [spec(["W_ACT_02", "W_ACT_03"]), "Wing-root board VBAT/GND pads → soldered ESC + / − pads"], "W_ACT_02", w=420)
C(1585, 2215, ["W_ACT_01", "W_ACT_04"], "Wing-root power pads to ESC", ["10 AWG × 2 RD/BK · " + lens(["W_ACT_01", "W_ACT_04"]), "Board pads → soldered + / − pads"], "W_ACT_04", w=305)

# group callouts for the split bundles + phases/caps/pusher (placed in clear areas)
callout(700, 1760, "ACT 46–48 · 49–51", "r5", "5 V UBEC ports to wing-root boards (LEDs)",
        ["22 AWG × 2 RD/BK each · " + lens(["W_ACT_46", "W_ACT_51"]), "KK 3-pin at the UBEC, S not wired · solder pad on the board"], 400, PILLS["W_ACT_47"])
callout(1585, 2112, "ACT 42–45", "r12", "12 V UBEC ports to wing roots",
        ["22 AWG × 2 RD/BK each · " + lens(["W_ACT_42", "W_ACT_45"]), "KK 3-pin, S not wired · servos 2.2 A pk"], 305, PILLS["W_ACT_44"])

# ================================================================== assemble the drawing
DRAW_H = 2470
DRAW = ["<g id='parts'>"] + P + ["</g><g id='wires'>"] + L_WIRE_THICK + L_WIRE_THIN + ["</g><g id='labels'>"] + L_TOP + ["</g><g id='callouts'>"] + L_CALL + ["</g><g id='pills'>"] + L_PILL + ["</g>"]
OUT = {"draw": "".join(DRAW), "drawn": sorted(DRAWN), "pills": PILLS, "fam": FAMOF}
print("drawn", len(DRAWN))

# ================================================================== SHEET: title, legend, key, notes, schedule
def box(x, y, w, h, title=None):
    o = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="#ffffff" stroke="#d3d8e2" stroke-width="1.4"/>'
    if title: o += txt(x + 22, y + 32, title, 13, "#5a6375", 800, "start", 'letter-spacing="1.2"')
    return o

def pill_svg(x, y, s, fam, dashed=False, h=21):
    w = 10 + 7.3 * len(s); da = ' stroke-dasharray="4 3" stroke="#fff" stroke-width="1.6"' if dashed else ""
    return (f'<rect x="{x:.1f}" y="{y-h/2:.1f}" width="{w:.1f}" height="{h}" rx="{h/2}" fill="{FAM[fam][0]}"{da}/>'
            + txt(x + w/2, y + 4.3, s, 11.5, "#fff", 800)), w

S2 = []
Y0 = 2500
S2.append(txt(60, Y0 + 60, "SAGE eVTOL UAV · avionics wiring, pictorial schematic", 46, "#1d2330", 800, "start"))
S2.append(txt(2640, Y0 + 58, f"Rev A · {datetime.date.today().strftime('%d %b %Y')} · not to scale", 22, "#3d4555", 500, "end"))
S2.append(txt(60, Y0 + 98, "Power, VTOL and forward propulsion, flight controller, Molex wing-root / boom / battery connectors, companion computer, camera and radio. "
                           "Every wire carries its harness ID; gauge, connectors and length are in the callouts and the schedule below.", 18, "#3d4555", 500, "start"))

# legend
LY = Y0 + 130
S2.append(box(60, LY, 1250, 300, "LEGEND"))
S2.append(txt(82, LY + 68, "Wire ID pills, coloured by supply or signal family", 14, "#1d2330", 700, "start"))
fams = list(FAM.items())
for i, (k, (col, nm)) in enumerate(fams):
    cx = 84 + (i % 4) * 300; cy = LY + 104 + (i // 4) * 38
    p, w = pill_svg(cx, cy, "ID", k); S2.append(p + txt(cx + w + 12, cy + 5, nm, 13.5, "#3d4555", 500, "start"))
lines = ["Solid outline: specified in the harness YAMLs. Dashed outline: part not in the CAD yet (incl. the Molex boards), or link not defined (TBC).",
         "Each strand is drawn in its conductor colour from the YAML (red + / black − on power pairs; phases yellow, green, blue).",
         "Crossing wires are not connected. Thin wires are drawn over thick ones.",
         "Pill text is the cable ID without the W_ prefix (ACT 05 = W_ACT_05). Grouped pills: ACT 36–37 = W_ACT_36 and W_ACT_37."]
for i, l in enumerate(lines): S2.append(txt(82, LY + 196 + i * 24, l, 13.5, "#3d4555", 500, "start"))

# connector key
KX = 1340
S2.append(box(KX, LY, 1300, 300, "CONNECTOR KEY"))
keys = [(molex_key, "Molex EXTreme Guardian HD"), (lambda x, y: xt90(x, y, True, True), "XT30U"),
        (kk3, "KK 254 3-pin (DuPont)"), (lambda x, y: gh(x, y, 4), "JST GH 4-pin"), (lambda x, y: gh(x, y, 6), "JST GH 6-pin"),
        (lambda x, y: gh(x, y, 2) , "JST XH 2-pin"), (lambda x, y: gh(x, y, 6).replace('#f4f4f4', '#fff8e8'), "Molex CLIK-Mate 6-pin"),
        (m5plug, "M5 4-pin (servo)"), (rj45plug, "RJ45 (8P8C)"), (lambda x, y: port_usb(x - 15, y), "USB-A / breakout"),
        (lambda x, y: f'<rect x="{x-14}" y="{y-7}" width="28" height="14" rx="2" fill="#d9a441" stroke="#7a5a15"/>', "Solder pads"),
        (ring_lug, "Ring lug, 3 mm stud"), (lambda x, y: f'<circle cx="{x}" cy="{y}" r="7" fill="#d9a441" stroke="#7a5a15"/><circle cx="{x}" cy="{y}" r="2.5" fill="#333"/>', "MMCX"),
        (lambda x, y: f'<rect x="{x-16}" y="{y-8}" width="32" height="16" rx="2" fill="#2b2f37"/>', "SIYI 9 / 4-pin housing"),
        (lambda x, y: f'<rect x="{x-16}" y="{y-7}" width="32" height="14" rx="5" fill="#3d4555"/><rect x="{x-11}" y="{y-3}" width="22" height="6" rx="2" fill="#c9a24a"/>', "Solder splice"),
        (splice_tbc, "TBC / not defined")]
for i, (fn, nm) in enumerate(keys):
    cx = KX + 90 + (i % 6) * 205; cy = LY + 78 + (i // 6) * 78
    S2.append(f'<g transform="translate({cx} {cy}) scale(1.7) translate({-cx} {-cy})">' + fn(cx, cy) + "</g>" + txt(cx, cy + 40, nm, 12.5, "#3d4555", 600))

# notes
NY = LY + 330
notes = ["Parts are drawn as pictures, not to scale. Placement is logical: nose at the top, aft at the bottom, left wing on the left. Real routing is in sage_harness_topview.html.",
         "Motor numbering follows ArduPilot QuadPlane Quad X: 1 front right, 2 rear left, 3 front left, 4 rear right. ESC 1 of each wing drives the forward-boom motor.",
         "PDB pad positions are representative. Pads used: 1–4 VTOL motors, 5 pusher ESC, 7 UBEC 12 V, 8 UBEC 5 V; pad 6 is unused.",
         "Cube connector positions are representative. AUX OUT 1–5 carry ESC signal, MAIN OUT 1–6 carry LED PWM; the servo-rail power slots stay empty.",
         "Wing roots: one Molex EXTreme Guardian HD 2P+30S+2P per wing (F 2195640027 fuselage, M 2195620027 wing) on small PCBs; pin map from the WingRoot KiCad boards.",
         "Boom joints: Molex 3P+15S (F 2195640013 wing, M 2195620013 boom). Front carries phases + LED; rear adds the ruddervator servo power and CAN.",
         "Battery: Molex 3P+15S+3P (M 2195620023, PDB-side board) per pack; 3 contacts per pole. W_PWR_10/11 gauge (8 AWG) to confirm; balance pins not wired yet.",
         "ESC input capacitors are listed as 330 µF 50 V, below the 50.4 V of a full 12S pack. Check the rating before fitting (63 V or more).",
         "Lengths are estimates from the V2 top-view routes (route × 1.15 + 100 mm); the YAMLs still carry 0. Phase-lead gauge is not set in the YAMLs.",
         "The 5 V UBEC, CAN splitter and USB-TTL converter are not in the CAD yet (dashed). The harness/alternatives variant (dongles on the 5 V UBEC) is not drawn.",
         "ESC telemetry: the 5 T pads share one line to Cube GPS1 RX (SERIAL3_PROTOCOL 16, DShot on the ESC outputs). Bench-test the shared line with all 5 ESCs."]
S2.append(box(60, NY, 2580, 60 + 26 * math.ceil(len(notes) / 2) + 10, "NOTES"))
for i, n in enumerate(notes):
    cx = 82 + (i % 2) * 1290; cy = NY + 66 + (i // 2) * 26
    S2.append(txt(cx, cy, "•  " + n, 13.5, "#1d2330", 500, "start"))
NH = 60 + 26 * math.ceil(len(notes) / 2) + 10

# schedule
SY = NY + NH + 50
S2.append(txt(60, SY, "WIRE AND CONNECTOR SCHEDULE", 26, "#1d2330", 800, "start"))
def rng(a, b): return [f"W_ACT_{i:02d}" for i in range(a, b + 1)]
SCHED = [
 ("PACK AND POWER DISTRIBUTION", [
   (["W_PWR_10", "W_PWR_11"], "PWR 10 · 11", "pack", "Battery connector boards to PDB J2", ["8 AWG × 2 RD/BK each (TBC) · " + lens(["W_PWR_10", "W_PWR_11"]), "Molex 2195620023 board pads → ring lugs on the J2 studs"]),
   (["W_PWR_04"], None, "pack", "J2 capacitor across B+ / B−", ["220 µF 100 V electrolytic · leads as short as possible", "Ring lugs, 3 mm stud → capacitor leads"]),
   (["W_PWR_03"], None, "sig", "PDB soft switch to pushbutton", [spec(["W_PWR_03"]), "JST XH 2-pin (SXH-001T-P0.6) → button C / NO"]),
   (["W_PWR_01", "W_PWR_02"], "PWR 01 · 02", "pack", "PDB pads 7, 8 to UBEC 12 V / 5 V inputs", ["16 AWG × 2 RD/BK · factory UBEC input leads", "Soldered to the PDB pads · " + lens(["W_PWR_01", "W_PWR_02"])]),
   (["W_PWR_05", "W_PWR_06", "W_PWR_07", "W_PWR_08"], "PWR 05–08", "pack", "PDB pads 1–4 to wing-root power pads", ["10 AWG × 2 RD/BK each · " + lens(["W_PWR_05", "W_PWR_08"]), "Soldered on the PDB → wing-root board VBAT / GND pads"]),
   (["W_PWR_09"], None, "pack", "PDB pad 5 to pusher ESC", [spec(["W_PWR_09"]), "Soldered at both ends"]),
 ]),
 ("VTOL PROPULSION, WING SIDE", [
   (["W_ACT_01", "W_ACT_02", "W_ACT_03", "W_ACT_04"], "ACT 01–04", "pack", "Wing-root power pads to VTOL ESC battery pads", ["10 AWG × 2 RD/BK each · " + lens(rng(1, 4)), "Wing-side board pads → soldered + / − pads"]),
   (rng(5, 8), "ACT 05–08", "pack", "VTOL ESC phase pads to boom boards", ["3 wires YE/GN/BU · gauge TBC · " + lens(rng(5, 8)), "Soldered at the ESC → wing-side boom board P1–P3"]),
   (rng(63, 66), "ACT 63–66", "pack", "Motor phase leads to boom boards", ["Motor's own leads, trimmed on assembly (not in BOM)", "Soldered to the boom-side board P1–P3"]),
   (rng(32, 39), "ACT 32–39", "pack", "ESC input capacitors, 2 per VTOL ESC", ["330 µF 50 V (from the ESC box) · check ≥ 63 V", "Legs soldered to the ESC capacitor pads, observe polarity"]),
 ]),
 ("FORWARD THRUST", [
   (["W_ACT_09"], None, "pack", "Pusher ESC phases to VT4130", ["3 wires YE/GN/BU · gauge TBC · " + lens(["W_ACT_09"]), "Soldered at the ESC → motor leads"]),
   (["W_ACT_40", "W_ACT_41"], "ACT 40–41", "pack", "Pusher ESC input capacitors", ["330 µF 50 V × 2 · check ≥ 63 V", "Soldered to the ESC capacitor pads"]),
   (["W_ACT_56"], None, "sig", "Cube AUX OUT 5 to pusher ESC signal", [spec(["W_ACT_56"]), "KK 3-pin at the Cube, power slot empty → ESC S / GND pads"]),
 ]),
 ("FLIGHT CONTROLLER AND SENSORS", [
   (["W_FC_01"], None, "r5", "PDB FC port to Cube POWER1", [spec(["W_FC_01"]), "JST GH 6-pin (order assumed) → CLIK-Mate 6-pin"]),
   (["W_FC_02"], None, "can", "Cube CAN1 to GNSS CAN1.1", [spec(["W_FC_02"]), "JST GH 4-pin · GNSS is the end node: CAN_TERM=1, CAN1.2 unused"]),
   (["W_FC_03"], None, "sig", "Cube I2C2 to TrueSpeed V2 airspeed", [spec(["W_FC_03"]), "JST GH 4-pin · sensor connector and pin order TBC (Sierra)"]),
   (["W_FC_04"], None, "sig", "Cube GPS2 (UART8) to GRF-500", [spec(["W_FC_04"]), "JST GH 6-pin → LightWare Pixhawk adapter"]),
   (["W_FC_05"], None, "can", "Cube CAN2 to CAN splitter P1", [spec(["W_FC_05"]), "JST GH 4-pin both ends · pin 1 (5 V) not wired"]),
 ]),
 ("WING ROOTS, FUSELAGE SIDE (MOLEX F BOARD)", [
   (["W_ACT_42", "W_ACT_43", "W_ACT_44", "W_ACT_45"], "ACT 42–45", "r12", "UBEC 12 V ports 1–4 to wing roots (servo power)", ["22 AWG × 2 RD/BK each · " + lens(rng(42, 45)), "KK 3-pin, S not wired → board solder pads"]),
   (rng(46, 51), "ACT 46–51", "r5", "UBEC 5 V ports 1–6 to wing roots (LED power)", ["22 AWG × 2 RD/BK each · " + lens(rng(46, 51)), "KK 3-pin, S not wired → board solder pads"]),
   (rng(52, 55), "ACT 52–55", "sig", "Cube AUX OUT 1–4 to wing roots (ESC signal)", ["26 AWG twisted pair WH/BK · " + lens(rng(52, 55)), "KK 3-pin, power slot empty → board solder pads"]),
   (rng(57, 62), "ACT 57–62", "sig", "Cube MAIN OUT 1–6 to wing roots (LED PWM)", ["26 AWG twisted pair WH/BK · " + lens(rng(57, 62)), "KK 3-pin, power slot empty → board solder pads"]),
   (rng(28, 31), "ACT 28–31", "can", "CAN splitter P2–P5 to wing roots (servo CAN)", ["26 AWG × 3 YE/GN/BK · " + lens(rng(28, 31)), "JST GH 4-pin, 5 V not wired → board pads · twist H/L"]),
 ]),
 ("WING SIDE (MOLEX M BOARD TO CONSUMERS)", [
   (["W_ACT_10", "W_ACT_12", "W_ACT_19", "W_ACT_21"], "ACT 10 · 12 · 19 · 21", "r12", "Wing root to servos, 12 V and GND", ["26 AWG × 2 RD/BK each · " + lens(["W_ACT_10", "W_ACT_21"]), "Ailerons: → M5 4-pin · ruddervators: → rear-boom board"]),
   (["W_ACT_11", "W_ACT_13", "W_ACT_20", "W_ACT_22"], "ACT 11 · 13 · 20 · 22", "can", "Wing root to servos, CAN pair", ["26 AWG × 2 YE/GN twisted · " + lens(["W_ACT_11", "W_ACT_22"]), "Ailerons: → M5 4-pin · ruddervators: → rear-boom board"]),
   (["W_ACT_14", "W_ACT_15", "W_ACT_23", "W_ACT_24"], "ACT 14 · 15 · 23 · 24", "r5", "Wing root to boom boards (StrobeIT LEDs)", ["22 AWG × 3 RD/WH/BK each · " + lens(["W_ACT_14", "W_ACT_24"]), "Wing-root pads → wing-side boom board LED pads"]),
   (["W_ACT_16", "W_ACT_25"], "ACT 16 · 25", "r5", "Wing root to winglet StrobeIT-Pro", ["22 AWG × 3 RD/WH/BK each · " + lens(["W_ACT_16", "W_ACT_25"]), "Soldered to the LED pads (5V, SIG, GND)"]),
   (["W_ACT_17", "W_ACT_18", "W_ACT_26", "W_ACT_27"], "ACT 17 · 18 · 26 · 27", "sig", "Wing root to VTOL ESC signal pads", ["26 AWG × 3 YE/WH/BK (T, S, GND) · " + lens(["W_ACT_17", "W_ACT_27"]), "Soldered to the ESC signal pads"]),
 ]),
 ("BOOM JOINTS, BOOM SIDE (MOLEX M BOARD)", [
   (["W_ACT_67", "W_ACT_68", "W_ACT_71", "W_ACT_72"], "ACT 67 · 68 · 71 · 72", "r5", "Boom boards to motor-mount StrobeIT LEDs", ["22 AWG × 3 RD/WH/BK each · " + lens(["W_ACT_67", "W_ACT_72"]), "Boom-side board pads → LED pads (5V, SIG, GND)"]),
   (["W_ACT_69", "W_ACT_73"], "ACT 69 · 73", "r12", "Rear-boom boards to ruddervator servo power", ["26 AWG × 2 RD/BK each · " + lens(["W_ACT_69", "W_ACT_73"]), "Board pads → M5 4-pin male (servo lead)"]),
   (["W_ACT_70", "W_ACT_74"], "ACT 70 · 74", "can", "Rear-boom boards to ruddervator servo CAN", ["26 AWG × 2 YE/GN twisted · " + lens(["W_ACT_70", "W_ACT_74"]), "Board pads → M5 4-pin male (servo lead)"]),
 ]),
 ("ESC TELEMETRY (T PADS, ONE SHARED LINE)", [
   (["W_TLM_01", "W_TLM_02", "W_TLM_03", "W_TLM_04"], "TLM 01–04", "sig", "Wing-root MF / MR_TLM to telemetry splice", ["26 AWG × 1 YE each · " + lens(["W_TLM_01", "W_TLM_04"]), "Board pad → solder splice with heat shrink"]),
   (["W_TLM_05"], None, "sig", "Pusher ESC T pad to telemetry splice", [spec(["W_TLM_05"]), "Soldered to the ESC T pad → solder splice"]),
   (["W_TLM_06"], None, "sig", "Telemetry splice to Cube GPS1 RX (SERIAL3)", [spec(["W_TLM_06"]), "Splice → JST GH 6-pin, pin 3 (RX) only"]),
 ]),
 ("COMPANION COMPUTER, CAMERA AND 5G", [
   (["W_CEL_06", "W_CEL_08"], "CEL 06 · 08", "r12", "UBEC 12 V HP to Jetson DC pads", ["16 AWG × 2 YE/BK → XT30U pair → 18 AWG × 2 RD/BK", "UBEC HP leads · pigtail soldered to the carrier pads"]),
   (["W_CEL_07", "W_CEL_04"], "CEL 07 · 04", "r12", "UBEC 12 V port 5 to SIYI A8 power", ["22 AWG × 2 RD/BK → XT30U pair → A8 cable (4 wires)", "KK 3-pin, S not wired · A8 4-pin power housing"]),
   (["W_CEL_01"], None, "eth", "SIYI A8 Ethernet to Jetson ETH", ["Supplied SIYI cable · 4 wires, 10/100 · " + lens(["W_CEL_01"]), "9-pin housing → RJ45 plug, crossover pairs"]),
   (["W_CEL_02", "W_CEL_03"], "CEL 02 · 03", "usb", "5G dongles to Jetson USB-A 1, 2", [spec(["W_CEL_02"]), "USB-A F breakout → USB-A M breakout"]),
   (["W_CEL_05"], None, "sig", "Cube TELEM2 to USB-TTL (Jetson USB-A 3)", [spec(["W_CEL_05"]), "JST GH 6-pin → 3-pin TTL header, 3.3 V logic"]),
 ]),
 ("RADIO LINK", [
   (["W_RF_01"], None, "sig", "Cube TELEM1 to Mesh Rider P3", [spec(["W_RF_01"]), "JST GH 6-pin → JST GH 4-pin, RESET empty"]),
   (["W_RF_02"], None, "eth", "Mesh Rider P2 to Jetson ETH 2", [spec(["W_RF_02"]), "JST GH 4-pin → RJ45 plug, crossover"]),
   (["W_RF_03"], None, "r5", "UBEC 5 V HP to Mesh Rider P4", [spec(["W_RF_03"]), "UBEC HP leads → JST GH 6-pin, all 6 pins"]),
   (["ANT"], "ANT 0 · 1", "rf", "Mesh Rider ANT 0 / 1 to antennas", ["MMCX male plugs on the radio · coax and antenna TBC", "Connectors defined in rf_system.yaml, cable not yet"], True),
 ]),
]
COLS, CWID, GAP = 4, 630, 20
colx = [60 + i * (CWID + GAP) for i in range(COLS)]
# flow sections into columns, balancing heights
items = []
for sec, rows in SCHED:
    items.append(("H", sec)); items += [("R", r) for r in rows]
heights = [42 if k == "H" else 92 for k, _ in items]
target = sum(heights) / COLS
col, cy = 0, SY + 40
colh = [0] * COLS
listed = set()
BREAK = {"FORWARD THRUST", "WING ROOTS, FUSELAGE SIDE (MOLEX F BOARD)", "ESC TELEMETRY (T PADS, ONE SHARED LINE)"}
for (k, it), hgt in zip(items, heights):
    if k == "H" and it in BREAK:
        col += 1; cy = SY + 40
    x = colx[col]
    if k == "H":
        S2.append(txt(x + 4, cy + 26, it, 13, "#5a6375", 800, "start", 'letter-spacing="1"'))
    else:
        ids, ptxt, fam, title, lns = it[:5]; dashed = len(it) > 5 and it[5]
        listed.update(ids)
        S2.append(f'<rect x="{x}" y="{cy}" width="{CWID}" height="{hgt-10}" rx="9" fill="#ffffff" stroke="#d3d8e2" stroke-width="1.2"' + (' stroke-dasharray="6 4"' if dashed else "") + '/>')
        p, w = pill_svg(x + 14, cy + 22, ptxt or short(ids[0]), fam, dashed)
        S2.append(p + txt(x + 24 + w, cy + 27, title, 14, "#1d2330", 750, "start"))
        for j, l in enumerate(lns): S2.append(txt(x + 16, cy + 52 + j * 18, l, 12.5, "#3d4555", 500, "start"))
    cy += hgt; colh[col] += hgt
SH = max(colh) + 60
PAGE_H = int(SY + 40 + SH)

missing = [c for c in CAB if c not in listed]
print("schedule missing:", missing)
not_drawn = [c for c in CAB if c not in DRAWN]
print("not drawn:", not_drawn)

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {PAGE_H}" width="{W}" height="{PAGE_H}" '
       f'font-family="Inter, \'Segoe UI\', Arial, sans-serif">'
       f'<rect width="{W}" height="{PAGE_H}" fill="#f4f6f9"/>' + "".join(DRAW) + "".join(S2) + "</svg>")
(OUTDIR / "sage_pictorial_schematic.svg").write_text(svg, encoding="utf-8")
html = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>SAGE avionics wiring, pictorial schematic</title>'
        f'<style>@page{{size:{W}px {PAGE_H}px;margin:0}}html,body{{margin:0;background:#f4f6f9}}svg{{display:block}}</style></head><body>{svg}</body></html>')
(OUTDIR / "sage_pictorial_schematic.html").write_text(html, encoding="utf-8")
print("page", W, "x", PAGE_H)
