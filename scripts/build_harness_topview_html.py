"""Build harness/harness_layout/sage_harness_topview.html - interactive, pure-vector top view of SAGE
with every harness cable routed to its device. CAD outlines come from the Fusion master
(_cad/topview_layers.json, made by cad_topview_extract.py). Drawing is 1:1 in mm (uniform scale).
Airframe: SAGE_Master_V2. Axes: X aft, Y right (SVG x = Y, SVG y = X, so the nose points up). Run: python scripts/build_harness_topview_html.py"""
import json, math, re, csv, datetime
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "harness" / "harness_layout"
CAD = json.load(open(OUT / "_cad" / "topview_layers.json"))

# ------------------------------------------------------------------ devices (from SAGE_Master_V2)
# name: (x, y, zone, label, in_cad)
D = {
 "JETSON": (-600, 0, "nose", "Jetson Orin NX", True),
 "CUBE": (-410, 0, "nose", "Cube Orange+ ADS-B", True),
 "MESH": (-503, 70, "nose", "Mesh Rider Mini", True),
 "GSM": (-503, 0, "nose", "Waveshare 5G (x2)", True),
 "GNSS": (-527, -20, "nose", "PrecisionPoint-Pro GNSS", True),
 "LIDAR": (-430, 0, "nose", "GRF-500 LiDAR", True),
 "ARSP": (-708, 25, "nose", "TrueSpeed V2 airspeed", True),
 "SWBTN": (-280, -302, "nose", "Power pushbutton", True),
 "CAM": (-680, 0, "nose", "SIYI A8 mini", True),
 "CAMXT30": (-680, -62, "nose", "A8 XT30 inline", False),
 "U2T": (-460, 95, "nose", "USB-TTL converter", False),
 "CANSPL": (-460, -70, "nose", "CAN splitter", False),
 "TLMSPL": (-300, -110, "nose", "ESC telemetry splice", False),
 "PDB": (585, 0, "aft", "AXL 400 PDB", True),
 "UBEC12": (676, 30, "aft", "KDE UBEC 12 V", True),
 "UBEC5": (676, -40, "aft", "KDE UBEC 5 V", False),
 "ESCFWD": (752, 0, "aft", "APD 120F3 (pusher)", True),
 "MOTFWD": (968, 0, "aftx", "VT4130 pusher", True),
 "BATT_FWD": (-347, 0, "batt", "Fwd battery conn (Molex)", True),
 "BATT_AFT": (353, 0, "batt", "Aft battery conn (Molex)", True),
}
for s, sd in ((1, "R"), (-1, "L")):
    fr, rr = ("1", "4") if s > 0 else ("3", "2")
    # Molex boards are not in the CAD yet: wing root between the joiners (old DB-25 / XT90 place),
    # boom boards at the boom-stub ends (front X -80, rear X 530).
    D[f"WR_{sd}_FUS"] = (200, s*486, f"root{sd}", f"Wing root {sd} (Molex 34p)", False)
    D[f"WR_{sd}_WING"] = (200, s*508, f"wing{sd}", "", False)
    D[f"FB_{sd}_W"] = (-70, s*830, f"wing{sd}", f"Front boom {sd} (Molex 18p)", False)
    D[f"FB_{sd}_B"] = (-92, s*830, f"wing{sd}", "", False)
    D[f"RB_{sd}_W"] = (520, s*830, f"wing{sd}", f"Rear boom {sd} (Molex 18p)", False)
    D[f"RB_{sd}_B"] = (542, s*830, f"wing{sd}", "", False)
    D[f"ESC{fr}"] = (67, s*635, f"wing{sd}", f"ESC VTOL{fr}", True)
    D[f"ESC{rr}"] = (67, s*725, f"wing{sd}", f"ESC VTOL{rr}", True)
    D[f"MOT{fr}"] = (-556, s*830, f"wing{sd}", f"VTOL{fr} 8020 PRO", True)
    D[f"MOT{rr}"] = (1045, s*830, f"wing{sd}", f"VTOL{rr} 8020 PRO", True)
    D[f"SRV{sd}1"] = (330, s*1360, f"wing{sd}", f"Aileron servo {sd}", True)
    D[f"SRV{sd}2"] = (1941, s*1139, f"wing{sd}", f"Ruddervator servo {sd}", True)
    D[f"LED{sd}1"] = (-557, s*857, f"wing{sd}", f"LED {sd}1 (fwd mount)", True)
    D[f"LED{sd}2"] = (1045, s*857, f"wing{sd}", f"LED {sd}2 (aft mount)", True)
    D[f"LED{sd}T"] = (130, s*1961, f"wing{sd}", f"LED {sd}T (winglet)", True)

LDIR = {"JETSON":"e","CUBE":"e","MESH":"e","GSM":"w","GNSS":"w","LIDAR":"w","ARSP":"e","SWBTN":"w","CAM":"w","CAMXT30":"w",
 "U2T":"e","CANSPL":"w","TLMSPL":"w","PDB":"w","UBEC12":"e","UBEC5":"w","ESCFWD":"e","MOTFWD":"e","BATT_FWD":"e","BATT_AFT":"e"}
for sd in "RL":
    fr, rr = ("1", "4") if sd == "R" else ("3", "2")
    LDIR.update({f"WR_{sd}_FUS":"s", f"FB_{sd}_W":"w" if sd == "L" else "e", f"RB_{sd}_W":"w" if sd == "L" else "e", f"ESC{fr}":"nw", f"ESC{rr}":"ne",
                 f"MOT{fr}":"se", f"MOT{rr}":"se", f"LED{sd}1":"ne", f"LED{sd}2":"ne", f"LED{sd}T":"s",
                 f"SRV{sd}1":"s", f"SRV{sd}2":"s"})

def dev_of(c):
    if c.startswith("JET_") or c in ("A8M_RJ45", "RF_RJ45") or re.match(r"WAV\d_EXT_M", c): return "JETSON"
    if c.startswith("FC_"): return "CUBE"
    if c == "RF_UBEC_HP": return "UBEC5"
    if c.startswith("RF_"): return "MESH"
    if c.startswith("WAV"): return "GSM"
    if c.startswith("U2T"): return "U2T"
    if c.startswith("GPS_"): return "GNSS"
    if c.startswith("ARSP"): return "ARSP"
    if c == "LRF_COMM": return "LIDAR"
    if c.startswith("CAN_SPL"): return "CANSPL"
    if c == "TLM_SPLICE": return "TLMSPL"
    if c == "SW_BTN": return "SWBTN"
    if c in ("A8M_NET", "A8M_PWR"): return "CAM"
    if c.startswith("A8M_XT30"): return "CAMXT30"
    if c.startswith("PDB_") or c == "CAP_BAT": return "PDB"
    if c.startswith("UBEC12"): return "UBEC12"
    if c.startswith("UBEC5"): return "UBEC5"
    if c.startswith(("ESC_FWD", "CAP_FWD")): return "ESCFWD"
    if c == "MOT_FWD": return "MOTFWD"
    if c.startswith("BATT_FWD"): return "BATT_FWD"
    if c.startswith("BATT_AFT"): return "BATT_AFT"
    m = re.match(r"WR_([LR])_(FUS|WING)", c)
    if m: return f"WR_{m.group(1)}_{m.group(2)}"
    m = re.match(r"(FB|RB)_([LR])_(ESC|MOT)", c)
    if m: return f"{m.group(1)}_{m.group(2)}_{'W' if m.group(3) == 'ESC' else 'B'}"
    m = re.match(r"(?:ESC|CAP)_VTOL(\d)", c)
    if m: return f"ESC{m.group(1)}"
    m = re.match(r"MOT_VTOL(\d)", c)
    if m: return f"MOT{m.group(1)}"
    m = re.match(r"SRV_([LR])(\d)", c)
    if m: return f"SRV{m.group(1)}{m.group(2)}"
    m = re.match(r"LED_([LR])(\d|T)", c)
    if m: return f"LED{m.group(1)}{m.group(2)}"
    raise KeyError(c)

SYS = {
 "bat":   ("#d64545", "Battery & motor power"),
 "phase": ("#3d4451", "Motor phases"),
 "v12":   ("#ef7d22", "12 V distribution"),
 "v5":    ("#d9a514", "5 V distribution"),
 "pwm":   ("#2f6fde", "Signal: DShot, PWM, ESC telemetry"),
 "can":   ("#8b4fd6", "CAN bus"),
 "data":  ("#169c74", "UART / I2C / Ethernet / USB"),
 "fcpwr": ("#d6408f", "FC power & switch"),
}
def classify(cid, n):
    n = (n or "").lower()
    if "phase" in n: return "phase"
    if "telemetry" in n and cid.startswith("W_TLM"): return "pwm"
    if "capacitor" in n: return "bat"
    if cid in ("W_PWR_10", "W_PWR_11") or "power, wing-root board" in n: return "bat"
    if "to led" in n and "board" in n or "5 v, signal, gnd" in n: return "v5"
    if cid in ("W_PWR_01", "W_PWR_02") or "power, pdb" in n or "power, wing split" in n or "forward esc power" in n: return "bat"
    if cid in ("W_FC_01", "W_PWR_03"): return "fcpwr"
    if "can pair" in n or "can_h" in n or cid in ("W_FC_02", "W_FC_05"): return "can"
    if "12 v" in n or "jetson board power" in n or "jetson xt30" in n or "camera xt30" in n or "a8-mini power" in n: return "v12"
    if cid in ("W_ACT_10", "W_ACT_12", "W_ACT_19", "W_ACT_21"): return "v12"
    if "5 v ubec" in n or "wing plug to led" in n: return "v5"
    if "pwm" in n or "esc signal" in n or "signal: t, s" in n or "signal and ground" in n: return "pwm"
    return "data"

# ------------------------------------------------------------------ routing (V2 fuselage)
# Nose bay ends at the fwd battery well (X -359..-181); the payload bay (X -175..337) has side frames at
# Y +-265..271, so fuselage runs use side channels outboard of them (Y +-CH) and cross over to the
# centreline ahead of the bay (X XF) and behind the aft battery well (X XA).
CH, TR, WC, LP, XF, XA = 290, 120, 190, 3.0, -205, 545
lanes = {}
def lane(group):
    k = lanes.get(group, 0); lanes[group] = k + 1
    return LP * ((k + 1) // 2) * (1 if k % 2 else -1)

def route(da, db, sk, cid):
    xa, ya, za = D[da][:3]; xb, yb, zb = D[db][:3]
    A, B = (xa, ya), (xb, yb)
    zs = {za, zb}
    if za == zb and za in ("nose", "aft"):
        return [A, (xa, yb), B]
    if zs <= {"aft", "aftx"}:
        return [A, (xa, yb), B]
    if "batt" in zs:      # battery connector board -> PDB J2, port side channel
        bt, p = (A, B) if za == "batt" else (B, A)
        o = lane("ch-1")
        if bt[0] < 0:
            y = -(CH + o)
            pts = [bt, (bt[0], -90), (XF, -90), (XF, y), (XA + o, y), (XA + o, p[1]), p]
        else:
            pts = [bt, (bt[0], -90 + o), (XA + o, -90 + o), (XA + o, p[1]), p]
        return pts if bt == A else pts[::-1]
    if zs == {"nose", "aft"}:
        n, a = (A, B) if za == "nose" else (B, A)
        c = -1 if sk in ("v12", "v5", "fcpwr") else 1
        o = lane(f"ch{c}")
        t = c*(TR + o); y = c*(CH + o)
        pts = [n, (n[0], t), (XF, t), (XF, y), (XA + o*c, y), (XA + o*c, a[1]), a]
        return pts if za == "nose" else pts[::-1]
    root = [z for z in zs if z.startswith("root")]
    if root and zs & {"nose", "aft"}:
        s = 1 if root[0].endswith("R") else -1
        r, f = (A, B) if za.startswith("root") else (B, A)
        o = lane(f"ch{s}"); y = s*(CH + o)
        if f[0] < 0:
            t = s*(TR + o)
            pts = [f, (f[0], t), (XF, t), (XF, y), (r[0], y), r]
        else:
            pts = [f, (XA + o*s, f[1]), (XA + o*s, y), (r[0], y), r]
        return pts if f == A else pts[::-1]
    w = [z for z in zs if z.startswith("wing")][0]
    s = 1 if w.endswith("R") else -1
    def rv(pts, first): return pts if first == A else pts[::-1]
    names = (da, db)
    esc = next((n for n in names if n.startswith("ESC")), None)
    brd = next((n for n in names if n[:3] in ("FB_", "RB_")), None)
    wr = next((n for n in names if n.startswith("WR_")), None)
    if esc and brd:     # ESC phase pads -> boom board (wing side), out of the ESC cradle to the boom stub
        e, b = D[esc][:2], D[brd][:2]
        x = 40 if b[0] < 0 else 95
        return rv([e, (x, e[1]), (x, s*822), (b[0], s*822), b], e)
    if brd and not wr:  # boom board (boom side) -> motor / LED / tail servo, along the boom
        b = D[brd][:2]; t = D[db if brd == da else da][:2]
        tn = db if brd == da else da
        if tn.startswith("MOT"):
            return rv([b, (b[0], s*822), (t[0], s*822), t], b)
        o = lane(f"bm{s}")
        yb_ = s*(842 + abs(o)*0.6)
        if tn.startswith("LED"):
            return rv([b, (b[0], yb_), (t[0], yb_), t], b)
        return rv([b, (b[0], yb_), (1765, yb_), (1765, s*905), (t[0], s*905), t], b)   # through the tail boom joint
    r = D[wr][:2]; tn = db if wr == da else da; wd = D[tn][:2]
    if sk == "bat":      # wing-root power pads -> ESC battery input, in front of the main joiner
        if abs(wd[1]) < 680:
            pts = [r, (r[0] - 25, r[1]), (r[0] - 25, s*560), (60, s*560), (60, wd[1]), wd]
        else:
            pts = [r, (r[0] + 25, r[1]), (r[0] + 25, s*575), (110, s*575), (110, s*700), (75, s*700), (75, wd[1]), wd]
        return rv(pts, r)
    o = lane(f"w{s}"); x = WC + o
    if tn.startswith("ESC"):
        pts = [r, (r[0], s*520), (x, s*520), (x, wd[1] + s*(-18)), (wd[0], wd[1] + s*(-18)), wd]
    elif tn.endswith("T"):
        pts = [r, (r[0], s*520), (x, s*520), (x, s*1900), (wd[0], s*1900), wd]
    elif tn[:3] in ("FB_", "RB_"):   # to the boom board (wing side), along the stub
        yb_ = s*(814 - abs(o)*0.6)
        pts = [r, (r[0], s*520), (x, s*520), (x, yb_), (wd[0], yb_), wd]
    else:                            # aileron servo
        pts = [r, (r[0], s*520), (x, s*520), (x, wd[1]), wd]
    return rv(pts, r)

def plen(p): return sum(math.dist(a, b) for a, b in zip(p, p[1:]))

ORDER = {"bat": 0, "phase": 1, "v12": 2, "v5": 3, "fcpwr": 4, "pwm": 5, "can": 6, "data": 7}
raw = []
PINS_AT = {}   # (cable, connector) -> pins used at that end
ENDS = []      # (connector, pin, cable, wire colour, far connector, far pin) for every wire end
CONPINS = {}
for f in sorted((ROOT / "harness").glob("*.yaml")):
    d = yaml.safe_load(open(f, encoding="utf-8"))
    cab = d.get("cables") or {}
    for k, v in (d.get("connectors") or {}).items(): CONPINS.setdefault(k, v.get("pinlabels") or [])
    for conn in d.get("connections") or []:
        names = [list(x.keys())[0] if isinstance(x, dict) else x for x in conn]
        if len(names) != 3 or names[1] == "-->": continue
        a, cid, b = names
        c = cab.get(cid, {})
        raw.append((cid, f.stem, a, b, c))
        lst = lambda x: (lambda v: v if isinstance(v, list) else [v])(list(x.values())[0])
        pa, wr, pb = lst(conn[0]), lst(conn[1]), lst(conn[2])
        cols = c.get("colors") or []
        for i, w in enumerate(wr):
            col = cols[w - 1] if isinstance(w, int) and 0 < w <= len(cols) else ""
            PINS_AT.setdefault((cid, a), []).append(pa[i] if i < len(pa) else None)
            PINS_AT.setdefault((cid, b), []).append(pb[i] if i < len(pb) else None)
            if i < len(pa) and i < len(pb):
                ENDS.append((a, pa[i], cid, col, b, pb[i])); ENDS.append((b, pb[i], cid, col, a, pa[i]))
raw.sort(key=lambda r: (ORDER[classify(r[0], r[4].get("notes", ""))], r[0]))
# ------------------------------------------------------------------ Molex connector pairs: one group, full pin table
WR_POS = {"VBAT_F": "P1", "GND_F": "P2", "GND_R": "P3", "VBAT_R": "P4", "SV1_PWR": "A1+B1", "SV1_GND": "A2+B2", "SV1_CANH": "C1",
 "SV1_CANL": "D1", "SV2_PWR": "A6+B6", "SV2_GND": "A5+B5", "SV2_CANH": "C6", "SV2_CANL": "D6", "LED1_5V": "E1", "LED1_SIG": "D2",
 "LED1_GND": "C2", "LED2_5V": "E2", "LED2_SIG": "D3", "LED2_GND": "C3", "LED3_5V": "E3", "LED3_SIG": "D4", "LED3_GND": "C4",
 "MF_SIG": "E4", "MF_TLM": "D5", "MF_SGND": "B4", "MR_SIG": "E5", "MR_TLM": "C5", "MR_SGND": "E6", "NC": "A3, A4, B3"}
BOOM_POS = {"PH_A": "P1", "PH_B": "P2", "PH_C": "P3", "LED_5V": "D1+E1", "LED_SIG": "E2", "LED_GND": "D3+E3",
 "SV_PWR": "A1+B1+C1", "SV_GND": "A3+B3+C3", "SV_CANH": "B2", "SV_CANL": "C2"}
BAT_POS = {"BATT_NEG": "P1+P2+P3", "BATT_POS": "P4+P5+P6", **{f"B{i}": c for i, c in enumerate(
 ("A1", "B1", "C1", "D1", "E1", "D2", "E2", "C2", "E3", "D3", "C3", "B3", "A3"))}, "NC": "A2, B2"}
GROUPS = {}
for sd in "LR":
    GROUPS[f"WR_{sd}"] = dict(n=f"Wing root {sd} · Molex EXTreme Guardian HD 2P+30S+2P", pos=WR_POS,
        sides=[(f"WR_{sd}_FUS", "Fuselage side (F 2195640027)"), (f"WR_{sd}_WING", "Wing side (M 2195620027)")])
    for b, nm in (("FB", "Front"), ("RB", "Rear")):
        bp = BOOM_POS if b == "RB" else {**{k: v for k, v in BOOM_POS.items() if not k.startswith("SV")}, "NC": "A1–A3, B1–B3, C1–C3, D2"}
        if b == "RB": bp = {**BOOM_POS, "NC": "A2, D2"}
        GROUPS[f"{b}_{sd}"] = dict(n=f"{nm} boom joint {sd} · Molex EXTreme Guardian HD 3P+15S", pos=bp,
            sides=[(f"{b}_{sd}_W", "Wing / ESC side (F 2195640013)"), (f"{b}_{sd}_B", "Boom / motor side (M 2195620013)")])
for b, nm in (("BATT_FWD", "Forward"), ("BATT_AFT", "Aft")):
    GROUPS[b] = dict(n=f"{nm} battery connector · Molex EXTreme Guardian HD 3P+15S+3P", pos=BAT_POS,
        sides=[(b, "PDB side (M 2195620023)"), ("", "Battery side (cartridge, not in harness)")])
GRP_OF = {dv: g for g, v in GROUPS.items() for dv, _ in v["sides"] if dv}
for g, v in GROUPS.items():
    rows = {k: [[] for _ in v["sides"]] for k in v["pos"]}
    for conn, pin, cid, col, fc, fp in ENDS:
        try: dv = dev_of(conn)
        except KeyError: continue
        for i, (sdv, _) in enumerate(v["sides"]):
            if dv == sdv and pin in rows:
                rows[pin][i].append(dict(c=cid, w=col, to=f"{fc}.{fp}"))
    v["rows"] = [dict(p=k, pos=v["pos"][k], e=rows[k]) for k in v["pos"]]
    v["used"] = sum(1 for r in v["rows"] if any(r["e"]))

# ---- Molex boards are drawn as small rectangles; each cable lands on its own slot along the board
# (wing root: along X in contact-column order, power contacts at the ends; boom boards: along Y).
BOARDS = []
for sd, sg in (("L", -1), ("R", 1)):
    BOARDS += [dict(dev=f"WR_{sd}_FUS", x0=155, x1=245, y0=sg*478, y1=sg*492), dict(dev=f"WR_{sd}_WING", x0=155, x1=245, y0=sg*502, y1=sg*516),
               dict(dev=f"FB_{sd}_W", x0=-76, x1=-64, y0=sg*812, y1=sg*848), dict(dev=f"FB_{sd}_B", x0=-98, x1=-86, y0=sg*812, y1=sg*848),
               dict(dev=f"RB_{sd}_W", x0=514, x1=526, y0=sg*812, y1=sg*848), dict(dev=f"RB_{sd}_B", x0=536, x1=548, y0=sg*812, y1=sg*848)]
POWX = {"P1": 160, "P2": 165, "P3": 235, "P4": 240}
slot_n = {}
def slot(dv, conn, cid):
    pins = [q for q in PINS_AT.get((cid, conn), []) if q]
    sg = 1 if D[dv][1] > 0 else -1
    if dv.startswith("WR_"):
        pos = WR_POS.get(pins[0], "C3") if pins else "C3"
        if pos in POWX: base = POWX[pos]
        else: base = 175 + (int(re.sub(r"\D", "", pos.split("+")[0])[-1]) - 1) * 10
        k = slot_n.get((dv, base), 0); slot_n[(dv, base)] = k + 1
        return ("x", base + (k * 2.2 if base >= 175 else 0))
    pin = pins[0] if pins else ""
    base = 822 if pin.startswith("PH") else 842 if pin.startswith("SV") else 832
    k = slot_n.get((dv, base), 0); slot_n[(dv, base)] = k + 1
    return ("y", sg * (base + k * 2.5))
wlane = {}
def land(pts, dv, conn, cid, at_start):
    pts = [list(q) for q in pts]
    if at_start: pts.reverse()
    E = pts[-1]; N = pts[-2]; ax, v = slot(dv, conn, cid)
    if ax == "x":
        if abs(N[0] - E[0]) < 1e-6: N[0] = v
        E[0] = v
        if dv.endswith("_WING") and len(pts) > 2:   # wing side: own lane for the run out of the board
            M = pts[-3]
            if abs(abs(N[1]) - 520) < 1e-6 and abs(M[1] - N[1]) < 1e-6:
                sg = 1 if N[1] > 0 else -1; k = wlane.get(sg, 0); wlane[sg] = k + 1
                N[1] = M[1] = sg * (521 + k * 2.6)
    else:   # boom boards: run along the boom at the slot's own Y, enter the board fore-aft
        M = pts[-3] if len(pts) > 2 else None
        if abs(N[0] - E[0]) < 1e-6 and M and abs(M[1] - N[1]) < 1e-6:
            M[1] = N[1] = v
        elif abs(N[1] - E[1]) < 1e-6: N[1] = v
        E[1] = v
    if at_start: pts.reverse()
    out = []
    for q in pts:
        if not out or abs(q[0] - out[-1][0]) > 1e-6 or abs(q[1] - out[-1][1]) > 1e-6: out.append(tuple(q))
    return out

cables = []
for cid, fs, a, b, c in raw:
    da, db = dev_of(a), dev_of(b)
    sk = classify(cid, c.get("notes", ""))
    local = da == db
    pts = [] if local else route(da, db, sk, cid)
    if pts:
        if da[:3] in ("WR_", "FB_", "RB_"): pts = land(pts, da, a, cid, True)
        if db[:3] in ("WR_", "FB_", "RB_"): pts = land(pts, db, b, cid, False)
    L = plen(pts) if pts else 0
    cables.append(dict(id=cid, h=fs.replace("_system", ""), a=a, b=b, da=da, db=db, s=sk,
        g=str(c.get("gauge", "") or ""), n=c.get("wirecount", ""), note=c.get("notes", ""),
        p=[[round(x, 1), round(y, 1)] for x, y in pts], L=round(L), cut=0 if local else math.ceil((L*1.15 + 100)/10)*10))

# ------------------------------------------------------------------ CAD -> svg paths
NICE = {"AV_FC_CubeOrangePlus_ADSB": "Cube Orange+", "AV_Radio_DoodleLabs_RM2450_Mini": "Mesh Rider Mini",
 "AV_GSM_DualTelet_Waveshare": "Waveshare 5G", "AV_GNSS_Sierra_PrecisionPoint_Pro": "GNSS", "AV_LiDAR_LightWare_GRF500": "GRF-500",
 "AV_Airspeed_Sierra_TrueSpeedV2": "TrueSpeed", "AV_Power_Switch_22mm": "Power switch", "AV_Jetson_OrinNX_DevKit": "Jetson Orin NX",
 "AV_PDB_AXL400": "AXL 400 PDB", "AV_BEC_KDE_UBECUVC": "KDE UBEC", "AV_ESC_APD_120F3": "APD 120F3 ESC",
 "AV_Camera_SIYI_A8mini": "SIYI A8 mini", "AV_Camera_SIYI_A8mini_STEP": "SIYI A8 mini",
 "BATT_Bay_Receptacle_Top": "Battery bay receptacle", "COTS_Motor_VT4130FW_300KV": "VT4130 pusher", "AV_LED_StrobeIT_Pro": "StrobeIT-Pro", "AV_LED_StrobeIT": "StrobeIT",
 "AV_Antenna_Whip": "Antenna", "COTS_Servo_Z1500H": "Z1500H servo", "COTS_Motor_VT8020PRO_120KV": "VT8020 PRO",
 "CON_DSUB25_Female": "DB-25 F", "CON_DSUB25_Male": "DB-25 M", "CON_XT90_Female": "XT90 F", "CON_XT90_Male": "XT90 M",
 "CON_M8_4pin_Female": "M8 4p F", "CON_M8_4pin_Male": "M8 4p M", "CON_M8_3pin_Female": "M8 3p F", "CON_M8_3pin_Male": "M8 3p M",
 "CON_Phase3_Bullet4mm_Female": "Phase 3p F", "CON_Phase3_Bullet4mm_Male": "Phase 3p M"}
def nice(key, layer):
    last = key.split("|")[0].split("+")[-1]
    base = re.sub(r" v\d+:\d+$|:\d+$", "", last)
    return NICE.get(base, key.split("|")[-1] if "|" in key else base)
cad = []
OLD_CON = ("CON_DSUB25", "CON_XT90", "CON_M8_", "CON_Phase3")   # superseded by the Molex boards (Dec 2026)
for o in CAD:
    if o["layer"] == "connector" and any(t in o["key"] for t in OLD_CON): continue
    d_ = " ".join("M" + " L".join(f"{y:g} {x:g}" for x, y in r) + "Z" for r in o["rings"])
    cad.append(dict(l=o["layer"], k=nice(o["key"], o["layer"]), d=d_, bb=o["bb"]))

data = dict(cad=cad, cables=cables, sys={k: {"c": v[0], "n": v[1]} for k, v in SYS.items()},
            dev={k: dict(x=v[0], y=v[1], z=v[2], n=v[3], cad=v[4], ld=LDIR.get(k, "e")) for k, v in D.items()},
            grp=GRP_OF, groups=GROUPS, boards=BOARDS, built=datetime.date.today().isoformat())
html = (Path(__file__).parent / "harness_topview_template.html.in").read_text(encoding="utf-8")
html = html.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":")))
(OUT / "sage_harness_topview.html").write_text(html, encoding="utf-8")
with open(OUT / "harness_route_lengths.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["cable", "harness", "from", "to", "gauge", "wires", "system", "plan_route_mm", "est_cut_length_mm"])
    for c in sorted(cables, key=lambda c: c["id"]):
        w.writerow([c["id"], c["h"], c["a"], c["b"], c["g"], c["n"], SYS[c["s"]][1], c["L"] or "local", c["cut"] or "local"])
print("cables", len(cables), "html KB", round(len(html)/1024))
