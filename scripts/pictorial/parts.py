"""Pictorial part drawings (SVG snippets). Each function returns an SVG string centred/placed at the given
coordinates. Styling follows the template: flat, softly shaded product pictures, not to scale."""
import math

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def txt(x, y, s, size=12, fill="#1d2330", w=500, anchor="middle", extra=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" font-weight="{w}" fill="{fill}" text-anchor="{anchor}" {extra}>{esc(s)}</text>'

def label(x, y, title, sub=None, anchor="middle", size=17):
    o = txt(x, y, title, size, "#1d2330", 700, anchor)
    if sub:
        o += txt(x, y + size * 0.95, sub, size * 0.68, "#5a6375", 500, anchor)
    return o

def shadow_rect(x, y, w, h, r=8, fill="#2a2f3a", stroke="#11141a", sw=1.5, dashed=False):
    d = ' stroke-dasharray="8 5"' if dashed else ""
    return (f'<rect x="{x+3}" y="{y+5}" width="{w}" height="{h}" rx="{r}" fill="#0b0e14" opacity=".14"/>'
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

def dashed_frame(x, y, w, h, r=10):
    return f'<rect x="{x-8}" y="{y-8}" width="{w+16}" height="{h+16}" rx="{r}" fill="none" stroke="#8a93a6" stroke-width="1.4" stroke-dasharray="7 5"/>'

# ---------------------------------------------------------------- propulsion
def motor(cx, cy, r=118, prop=330, name="", sub=""):
    o = [f'<circle cx="{cx}" cy="{cy}" r="{prop}" fill="#eef1f6" stroke="#b7bfcd" stroke-width="1.6" stroke-dasharray="10 8"/>']
    # two prop blades (pale)
    for a in (35, 215):
        t = math.radians(a)
        x2, y2 = cx + math.cos(t) * prop * 0.92, cy + math.sin(t) * prop * 0.92
        nx, ny = -math.sin(t) * 26, math.cos(t) * 26
        o.append(f'<path d="M{cx+nx*.4:.1f} {cy+ny*.4:.1f} Q{(cx+x2)/2+nx:.1f} {(cy+y2)/2+ny:.1f} {x2:.1f} {y2:.1f} '
                 f'Q{(cx+x2)/2-nx*.6:.1f} {(cy+y2)/2-ny*.6:.1f} {cx-nx*.4:.1f} {cy-ny*.4:.1f}Z" fill="#d6dbe4" stroke="#aab2c0" stroke-width="1.2"/>')
    o.append(f'<circle cx="{cx+4}" cy="{cy+7}" r="{r}" fill="#0b0e14" opacity=".16"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#2b2f37" stroke="#11141a" stroke-width="2"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r*0.86}" fill="#c96a24" stroke="#7a3d10" stroke-width="1.5"/>')
    for k in range(14):
        t = 2 * math.pi * k / 14
        x1, y1 = cx + math.cos(t) * r * 0.42, cy + math.sin(t) * r * 0.42
        x2, y2 = cx + math.cos(t) * r * 0.80, cy + math.sin(t) * r * 0.80
        o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#3a2412" stroke-width="{r*0.13:.1f}" stroke-linecap="round"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="{r*0.36}" fill="#3a3f49" stroke="#1b1e24" stroke-width="1.5"/>')
    o.append(f'<polygon points="' + " ".join(f"{cx+math.cos(math.radians(60*k+30))*r*0.16:.1f},{cy+math.sin(math.radians(60*k+30))*r*0.16:.1f}" for k in range(6)) + '" fill="#b9bfca" stroke="#555" stroke-width="1"/>')
    if name:
        o.append(label(cx, cy + r + 34, name, sub, size=17))
    return "".join(o)

def apd_esc(x, y, w=170, h=78, name="", flip=False):
    """ESC board, power pads on the right end (+,-), phases A B C on the left end (mirrored when flip)."""
    o = [shadow_rect(x, y, w, h, 6, "#14171d", "#000", 1.4)]
    o.append(f'<rect x="{x+28}" y="{y+12}" width="{w-56}" height="{h-24}" rx="3" fill="#20242c" stroke="#3a3f4a"/>')
    o.append(txt(x + w / 2, y + h / 2 - 4, "APD", 15, "#f2f2f2", 800))
    o.append(txt(x + w / 2, y + h / 2 + 12, "120F3[X] V2", 9.5, "#c9ced8", 600))
    o.append(txt(x + w / 2, y + h / 2 + 23, "120 A 12S", 7.5, "#9aa1ae", 500))
    pl, pr = (x + 10, x + w - 10)
    if flip: pl, pr = pr, pl
    for i, lab in enumerate(("A", "B", "C")):
        yy = y + 18 + i * 21
        o.append(f'<rect x="{pl-7}" y="{yy-6}" width="14" height="12" rx="2" fill="#d9a441" stroke="#7a5a15"/>')
        o.append(txt(pl, yy + 3.5, lab, 8, "#3a2b05", 700))
    for i, lab in enumerate(("+", "−")):
        yy = y + 24 + i * 30
        o.append(f'<rect x="{pr-8}" y="{yy-9}" width="16" height="18" rx="2" fill="#d9a441" stroke="#7a5a15"/>')
        o.append(txt(pr, yy + 4.5, lab, 12, "#3a2b05", 800))
    for i, lab in enumerate(("T", "S", "G")):
        xx = x + w / 2 - 20 + i * 20
        o.append(f'<rect x="{xx-5}" y="{y+h-9}" width="10" height="8" rx="1.5" fill="#d9a441" stroke="#7a5a15"/>')
    if name:
        o.append(txt(x + (w * 0.66 if flip else w * 0.34), y - 12, name, 15, "#1d2330", 700))
    return "".join(o)

def cap(cx, cy, h=46, wdt=22, label_txt=""):
    o = [f'<rect x="{cx-wdt/2}" y="{cy-h/2}" width="{wdt}" height="{h}" rx="5" fill="#2156a8" stroke="#0f2c5a" stroke-width="1.3"/>',
         f'<rect x="{cx+wdt/2-7}" y="{cy-h/2+2}" width="5" height="{h-4}" rx="2" fill="#c8d6ee" opacity=".8"/>',
         f'<ellipse cx="{cx}" cy="{cy-h/2+1}" rx="{wdt/2-1}" ry="3" fill="#9aa8bf"/>']
    if label_txt:
        o.append(txt(cx, cy + h / 2 + 13, label_txt, 9, "#5a6375", 600))
    return "".join(o)

def battery(x, y, w=230, h=150, title="12S Li-ion pack", big="25 Ah", sub=""):
    o = [shadow_rect(x, y, w, h, 14, "#1f232b", "#0b0d11", 2)]
    o.append(f'<rect x="{x+14}" y="{y+16}" width="{w-28}" height="{h-32}" rx="8" fill="#f7f8fb" stroke="#c9ced8"/>')
    o.append(f'<rect x="{x+14}" y="{y+16}" width="{w-28}" height="26" rx="8" fill="#2f6fde"/>')
    o.append(f'<rect x="{x+14}" y="{y+30}" width="{w-28}" height="12" fill="#2f6fde"/>')
    o.append(txt(x + 24, y + 34, title, 11.5, "#fff", 700, "start"))
    o.append(txt(x + 24, y + 78, big, 30, "#1d2330", 800, "start"))
    o.append(txt(x + 24, y + 100, sub, 9.5, "#5a6375", 500, "start"))
    o.append(f'<polygon points="{x+w-46},{y+92} {x+w-34},{y+70} {x+w-22},{y+92}" fill="#f2c12e" stroke="#7a5a15"/>')
    o.append(txt(x + w - 34, y + 89, "!", 12, "#1d2330", 800))
    return "".join(o)

def pdb(x, y, w=230, h=250, left=("3", "2", "6", "8"), right=("1", "4", "5", "7")):
    o = [shadow_rect(x, y, w, h, 10, "#15181f", "#000", 1.6)]
    o.append(txt(x + w / 2, y + 74, "AXLDRONE", 13, "#e9ecf2", 800))
    o.append(txt(x + w / 2, y + 96, "PDB-400A", 21, "#ffffff", 800))
    o.append(txt(x + w / 2, y + 113, "14–60 V · 400 A", 9, "#9aa1ae", 500))
    o.append(f'<rect x="{x+w/2-30}" y="{y+128}" width="60" height="40" rx="4" fill="#23272f" stroke="#3a3f4a"/>')
    o.append(txt(x + w / 2, y + 152, "HALL", 9, "#9aa1ae", 700))
    ys = [y + 40 + i * 50 for i in range(4)]
    for side, labs in ((x + 14, left), (x + w - 14, right)):
        for yy, lab in zip(ys, labs):
            for k, yo in enumerate((-10, 10)):
                o.append(f'<rect x="{side-11}" y="{yy+yo-7}" width="22" height="14" rx="2" fill="{"#d9a441"}" stroke="#7a5a15"/>')
            o.append(txt(side + (22 if side < x + w / 2 else -22), yy + 4, lab, 12, "#f2f2f2", 800))
    # J2 battery studs
    for k, (xx, c) in enumerate(((x + w / 2 - 40, "#c62828"), (x + w / 2 + 40, "#222"))):
        o.append(f'<circle cx="{xx}" cy="{y+h-28}" r="17" fill="#c9a24a" stroke="#6a5212" stroke-width="2"/>')
        o.append(f'<circle cx="{xx}" cy="{y+h-28}" r="7" fill="#8a6d1f"/>')
        o.append(txt(xx, y + h - 54, "+" if k == 0 else "−", 14, "#f2f2f2", 800))
    o.append(txt(x + w / 2, y + h - 4 + 18, "J2 battery studs (3 mm)", 9.5, "#5a6375", 600))
    # top headers
    o.append(f'<rect x="{x+60}" y="{y-12}" width="26" height="14" rx="2" fill="#f4f4f4" stroke="#777"/>')
    o.append(txt(x + 73, y - 18, "SW", 9, "#5a6375", 700))
    o.append(f'<rect x="{x+130}" y="{y-12}" width="44" height="14" rx="2" fill="#f4f4f4" stroke="#777"/>')
    o.append(txt(x + 152, y - 18, "FC", 9, "#5a6375", 700))
    return "".join(o)

def ubec(x, y, w=170, h=96, volts="12 V", ports=5, dashed=False):
    o = []
    if dashed: o.append(dashed_frame(x, y, w, h))
    o.append(shadow_rect(x, y, w, h, 12, "#2a6db5", "#123a66", 1.6))
    o.append(f'<rect x="{x+10}" y="{y+10}" width="{w-20}" height="{h-20}" rx="8" fill="#3b82d0" opacity=".55"/>')
    o.append(txt(x + w / 2, y + 36, "KDE", 15, "#fff", 800))
    o.append(txt(x + w / 2, y + 54, "UBECUVC", 11, "#e7f0fb", 700))
    o.append(txt(x + w / 2, y + 76, volts + " out", 15, "#fff", 800))
    return "".join(o)

def servo_rail(x, y, n, vertical=True, labels=None):
    o = []
    for i in range(n):
        xx, yy = (x, y + i * 18) if vertical else (x + i * 18, y)
        o.append(f'<rect x="{xx-7}" y="{yy-7}" width="14" height="14" rx="2" fill="#16181d" stroke="#000"/>')
        if labels:
            o.append(txt(xx + (-14 if vertical else 0), yy + (4 if vertical else -12), labels[i], 8, "#5a6375", 700, "end" if vertical else "middle"))
    return "".join(o)

# ---------------------------------------------------------------- flight controller & computers
def cube(x, y, w=470, h=240):
    o = [shadow_rect(x, y, w, h, 12, "#2d323c", "#14171d", 1.8)]
    o.append(f'<rect x="{x+w/2-70}" y="{y+52}" width="140" height="120" rx="10" fill="#e8742a" stroke="#8a3a0b" stroke-width="2"/>')
    o.append(f'<rect x="{x+w/2-60}" y="{y+60}" width="120" height="20" rx="5" fill="#f79a5a" opacity=".6"/>')
    o.append(txt(x + w / 2, y + 120, "CUBE", 26, "#1b1e24", 900))
    o.append(txt(x + w / 2, y + 142, "ORANGE+", 13, "#1b1e24", 800))
    return "".join(o)

def jetson(x, y, w=350, h=300):
    o = [shadow_rect(x, y, w, h, 8, "#1c5c3a", "#0b2b19", 1.6)]
    o.append(f'<rect x="{x+60}" y="{y+40}" width="{w-120}" height="{h-110}" rx="8" fill="#20242c" stroke="#0d0f13" stroke-width="2"/>')
    cx, cy = x + w / 2, y + 40 + (h - 110) / 2
    o.append(f'<circle cx="{cx}" cy="{cy}" r="68" fill="#121419" stroke="#3a3f4a" stroke-width="2"/>')
    for k in range(7):
        t = 2 * math.pi * k / 7
        o.append(f'<path d="M{cx} {cy} Q{cx+math.cos(t)*60:.1f} {cy+math.sin(t)*20:.1f} {cx+math.cos(t+0.6)*62:.1f} {cy+math.sin(t+0.6)*62:.1f}" stroke="#4a505c" stroke-width="7" fill="none" stroke-linecap="round"/>')
    o.append(f'<circle cx="{cx}" cy="{cy}" r="14" fill="#2b2f37"/>')
    o.append(txt(cx, y + h - 46, "JETSON ORIN NX", 13, "#e8f5ec", 800))
    o.append(txt(cx, y + h - 30, "dev kit carrier", 9.5, "#bcd8c6", 500))
    for i in range(10):  # 40-pin header hint
        o.append(f'<rect x="{x+90+i*17}" y="{y+12}" width="12" height="12" rx="1" fill="#1a1d23"/>')
    return "".join(o)

def port_rj45(x, y, side="right"):
    dx = 0 if side == "right" else -34
    return (f'<rect x="{x+dx}" y="{y-14}" width="34" height="28" rx="3" fill="#c9ced8" stroke="#6a7385"/>'
            f'<rect x="{x+dx+7}" y="{y-8}" width="20" height="14" rx="1" fill="#2a2f3a"/>')

def port_usb(x, y, side="right"):
    dx = 0 if side == "right" else -30
    return (f'<rect x="{x+dx}" y="{y-10}" width="30" height="20" rx="2" fill="#c9ced8" stroke="#6a7385"/>'
            f'<rect x="{x+dx+5}" y="{y-4}" width="20" height="8" fill="#2f6fde"/>')

def gnss(cx, cy, r=62, name="PrecisionPoint-Pro", sub="GNSS (CAN)"):
    o = [f'<circle cx="{cx+3}" cy="{cy+6}" r="{r}" fill="#0b0e14" opacity=".15"/>',
         f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#1f232b" stroke="#0b0d11" stroke-width="2"/>',
         f'<circle cx="{cx}" cy="{cy}" r="{r*0.78}" fill="#2b3038" stroke="#454b57"/>',
         f'<polygon points="{cx},{cy-r*0.5} {cx+r*0.22},{cy+r*0.2} {cx},{cy+r*0.08} {cx-r*0.22},{cy+r*0.2}" fill="#f2f2f2"/>']
    o.append(label(cx + r + 12, cy - 4, name, sub, anchor="start", size=14))
    return "".join(o)

def airspeed(cx, cy, name="TrueSpeed V2", sub="airspeed (CAN)"):
    o = [shadow_rect(cx - 50, cy - 28, 100, 56, 8, "#f4f5f8", "#7d879c", 1.4)]
    o.append(f'<rect x="{cx-6}" y="{cy-78}" width="12" height="52" rx="5" fill="#b9bfca" stroke="#6d7585"/>')
    o.append(f'<rect x="{cx-30}" y="{cy-14}" width="60" height="18" rx="3" fill="#2f6fde" opacity=".85"/>')
    o.append(txt(cx, cy - 1, "SIERRA", 9, "#fff", 800))
    o.append(label(cx, cy + 50, name, sub, size=14))
    return "".join(o)

def lidar(cx, cy, name="GRF-500", sub="rangefinder (serial)"):
    o = [shadow_rect(cx - 72, cy - 34, 144, 68, 8, "#1f232b", "#0b0d11", 1.6)]
    for dx in (-30, 30):
        o.append(f'<circle cx="{cx+dx}" cy="{cy}" r="20" fill="#0e1015" stroke="#5a606c" stroke-width="2"/>')
        o.append(f'<circle cx="{cx+dx-5}" cy="{cy-5}" r="5" fill="#8fb3ff" opacity=".6"/>')
    o.append(txt(cx, cy + 28, "LIGHTWARE", 7.5, "#9aa1ae", 700))
    o.append(label(cx, cy - 58, name, sub, size=14))
    return "".join(o)

def a8mini(cx, cy, name="SIYI A8 mini", sub="gimbal camera"):
    o = [shadow_rect(cx - 52, cy - 70, 104, 34, 8, "#e9ecf1", "#7d879c", 1.4)]
    o.append(f'<circle cx="{cx+3}" cy="{cy+8}" r="52" fill="#0b0e14" opacity=".14"/>')
    o.append(f'<circle cx="{cx}" cy="{cy+2}" r="52" fill="#eef0f4" stroke="#7d879c" stroke-width="1.6"/>')
    o.append(f'<circle cx="{cx}" cy="{cy+6}" r="30" fill="#1a1d23"/>')
    o.append(f'<circle cx="{cx}" cy="{cy+6}" r="16" fill="#2c3e64"/>')
    o.append(f'<circle cx="{cx-6}" cy="{cy}" r="5" fill="#9ec1ff" opacity=".7"/>')
    o.append(txt(cx, cy - 49, "SIYI", 11, "#1d2330", 800))
    o.append(label(cx, cy - 104, name, sub, size=14))
    return "".join(o)

def mesh_rider(x, y, w=180, h=104, name="Mesh Rider Mini", sub="Doodle Labs radio"):
    o = [shadow_rect(x, y, w, h, 8, "#cfd5df", "#6a7385", 1.6)]
    o.append(f'<rect x="{x+16}" y="{y+18}" width="{w-32}" height="{h-36}" rx="5" fill="#e6eaf0" stroke="#9aa3b3"/>')
    o.append(txt(x + w / 2, y + h / 2 - 2, "Mesh Rider Mini", 14, "#1d2330", 800))
    o.append(txt(x + w / 2, y + h / 2 + 15, "Doodle Labs RM-2450", 10, "#5a6375", 600))
    for dx in (40, w - 40):
        o.append(f'<rect x="{x+dx-6}" y="{y-10}" width="12" height="12" rx="2" fill="#d9a441" stroke="#7a5a15"/>')
    return "".join(o)

def antenna(cx, cy, hgt=150, tbc=True):
    o = [f'<rect x="{cx-6}" y="{cy-hgt}" width="12" height="{hgt-18}" rx="6" fill="#2b2f37" stroke="#11141a"/>',
         f'<rect x="{cx-9}" y="{cy-22}" width="18" height="22" rx="3" fill="#8b9099" stroke="#4a4f59"/>']
    return "".join(o)

def dongle(cx, cy, name=""):
    o = [shadow_rect(cx - 30, cy - 70, 60, 110, 10, "#ffffff", "#7d879c", 1.5)]
    o.append(f'<rect x="{cx-20}" y="{cy-56}" width="40" height="60" rx="6" fill="#e9f0fb" stroke="#9fb3d6"/>')
    o.append(txt(cx, cy - 22, "5G", 16, "#2f6fde", 800))
    o.append(f'<rect x="{cx-16}" y="{cy+40}" width="32" height="22" rx="2" fill="#c9ced8" stroke="#6a7385"/>')
    o.append(f'<rect x="{cx-10}" y="{cy+46}" width="20" height="8" fill="#2f6fde"/>')
    if name: o.append(txt(cx, cy - 82, name, 13, "#1d2330", 700))
    return "".join(o)

def breakout(cx, cy, label_txt="USB-A F", female=True):
    o = [f'<rect x="{cx-26}" y="{cy-16}" width="52" height="32" rx="4" fill="#1f4fa6" stroke="#0f2c5a" stroke-width="1.3"/>',
         f'<rect x="{cx-14}" y="{cy-(20 if female else 24)}" width="28" height="{10 if female else 14}" rx="1.5" fill="#c9ced8" stroke="#6a7385"/>',
         txt(cx, cy + 6, label_txt, 8, "#fff", 700)]
    return "".join(o)

def usb_ttl(x, y, w=120, h=40, dashed=True):
    o = []
    if dashed: o.append(dashed_frame(x, y, w, h, 8))
    o.append(shadow_rect(x, y, w, h, 4, "#d23a3a", "#6b1515", 1.3))
    o.append(txt(x + w / 2 + 8, y + h / 2 + 4, "USB-TTL 3.3 V", 9.5, "#fff", 700))
    o.append(f'<rect x="{x-26}" y="{y+8}" width="28" height="{h-16}" rx="2" fill="#c9ced8" stroke="#6a7385"/>')
    return "".join(o)

def can_splitter(x, y, w=150, h=58, dashed=True):
    o = []
    if dashed: o.append(dashed_frame(x, y, w, h, 8))
    o.append(shadow_rect(x, y, w, h, 5, "#1f232b", "#0b0d11", 1.4))
    o.append(txt(x + w / 2, y + 22, "CAN SPLITTER", 10, "#e9ecf2", 800))
    o.append(txt(x + w / 2, y + 36, "passive · 5 ports", 8, "#9aa1ae", 500))
    for i in range(5):
        xx = x + 18 + i * 28.5
        o.append(f'<rect x="{xx-9}" y="{y+h-12}" width="18" height="10" rx="1.5" fill="#f4f4f4" stroke="#777"/>')
        o.append(txt(xx, y + h + 12, f"P{i+1}", 8, "#5a6375", 700))
    return "".join(o)

def pushbutton(cx, cy, name="Power button", sub="16 mm latching, LED ring"):
    o = [f'<circle cx="{cx+2}" cy="{cy+5}" r="36" fill="#0b0e14" opacity=".15"/>',
         f'<circle cx="{cx}" cy="{cy}" r="36" fill="#c9ced8" stroke="#6a7385" stroke-width="2"/>',
         f'<circle cx="{cx}" cy="{cy}" r="27" fill="#e33" stroke="#7a1515" stroke-width="2"/>',
         f'<circle cx="{cx}" cy="{cy}" r="21" fill="#dfe3ea" stroke="#8a93a6" stroke-width="1.5"/>',
         f'<path d="M{cx-8} {cy-6} A11 11 0 1 0 {cx+8} {cy-6}" fill="none" stroke="#3d4555" stroke-width="3" stroke-linecap="round"/>',
         f'<line x1="{cx}" y1="{cy-14}" x2="{cx}" y2="{cy-2}" stroke="#3d4555" stroke-width="3" stroke-linecap="round"/>']
    o.append(label(cx, cy + 58, name, sub, size=13))
    return "".join(o)

# ---------------------------------------------------------------- wing equipment
def servo(cx, cy, name="", sub=""):
    o = [shadow_rect(cx - 50, cy - 26, 100, 52, 6, "#2b2f37", "#11141a", 1.5)]
    o.append(f'<rect x="{cx-62}" y="{cy-6}" width="124" height="12" rx="3" fill="#2b2f37" stroke="#11141a"/>')
    for dx in (-56, 56):
        o.append(f'<circle cx="{cx+dx}" cy="{cy}" r="3" fill="#cfd5df"/>')
    o.append(f'<circle cx="{cx+22}" cy="{cy}" r="14" fill="#c9ced8" stroke="#555"/>')
    o.append(f'<circle cx="{cx+22}" cy="{cy}" r="6" fill="#7a808b"/>')
    o.append(txt(cx - 14, cy + 4, "Z1500", 10, "#e9ecf2", 800))
    if name: o.append(label(cx, cy + 50, name, sub, size=13))
    return "".join(o)

def strobe_round(cx, cy, name="", sub=""):
    o = [f'<circle cx="{cx+2}" cy="{cy+4}" r="20" fill="#0b0e14" opacity=".16"/>',
         f'<circle cx="{cx}" cy="{cy}" r="20" fill="#1f232b" stroke="#000"/>',
         f'<circle cx="{cx}" cy="{cy}" r="11" fill="#fff" stroke="#bbb"/>',
         f'<circle cx="{cx}" cy="{cy}" r="6" fill="#e33"/>',
         f'<circle cx="{cx}" cy="{cy}" r="3" fill="#7bf"/>']
    if name: o.append(label(cx, cy + 38, name, sub, size=12.5))
    return "".join(o)

def strobe_pro(cx, cy, name="", sub=""):
    o = [shadow_rect(cx - 30, cy - 25, 60, 50, 5, "#1f232b", "#000", 1.3)]
    o.append(f'<circle cx="{cx-10}" cy="{cy-6}" r="9" fill="#fff" stroke="#bbb"/>')
    o.append(f'<circle cx="{cx+13}" cy="{cy-6}" r="7" fill="#3c3"/>')
    o.append(f'<circle cx="{cx+13}" cy="{cy+12}" r="7" fill="#e33"/>')
    if name: o.append(label(cx, cy + 44, name, sub, size=12.5))
    return "".join(o)

# ---------------------------------------------------------------- connectors (inline pictures)
def db25_pair(cx, cy, vertical=True):
    """DB-25 socket (fuselage) mated with plug (wing): drawn as two metal shells."""
    w, h = (46, 96) if vertical else (96, 46)
    o = [f'<rect x="{cx-w/2}" y="{cy-h/2}" width="{w}" height="{h}" rx="4" fill="#b7bec9" stroke="#59606d" stroke-width="1.5"/>',
         f'<rect x="{cx-w/2+8}" y="{cy-h/2+8}" width="{w-16}" height="{h-16}" rx="6" fill="#30343c"/>']
    for i in range(7):
        if vertical: o.append(f'<circle cx="{cx}" cy="{cy-h/2+16+i*10.5:.1f}" r="2" fill="#d9a441"/>')
        else: o.append(f'<circle cx="{cx-h/2+16+i*10.5:.1f}" cy="{cy}" r="2" fill="#d9a441"/>')
    return "".join(o)

def xt90(cx, cy, horizontal=True, small=False):
    s = 0.7 if small else 1.0
    w, h = 40 * s, 22 * s
    if not horizontal: w, h = h, w
    return (f'<rect x="{cx-w/2:.1f}" y="{cy-h/2:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3" fill="#f2c12e" stroke="#7a5a15" stroke-width="1.3"/>'
            f'<rect x="{cx-w/2+4:.1f}" y="{cy-h/2+4:.1f}" width="{w-8:.1f}" height="{h-8:.1f}" rx="2" fill="#e2a91a"/>')

def kk3(cx, cy):
    return f'<rect x="{cx-9}" y="{cy-6}" width="18" height="12" rx="1.5" fill="#16181d" stroke="#000"/>'

def m5plug(cx, cy):
    return (f'<circle cx="{cx}" cy="{cy}" r="9" fill="#5a606c" stroke="#2b2f37" stroke-width="1.4"/>'
            f'<circle cx="{cx}" cy="{cy}" r="4" fill="#1f232b"/>')

def rj45plug(cx, cy):
    return (f'<rect x="{cx-12}" y="{cy-9}" width="24" height="18" rx="2" fill="#dfe8f7" stroke="#6f8fc4" stroke-width="1.2"/>'
            f'<rect x="{cx-7}" y="{cy-4}" width="14" height="8" fill="#d9a441"/>')

def gh(cx, cy, n=4):
    w = 6 + n * 3.5
    return f'<rect x="{cx-w/2:.1f}" y="{cy-6}" width="{w:.1f}" height="12" rx="1.5" fill="#f4f4f4" stroke="#6a7385"/>'

def ring_lug(cx, cy):
    return (f'<circle cx="{cx}" cy="{cy}" r="9" fill="#c9a24a" stroke="#6a5212" stroke-width="1.4"/>'
            f'<circle cx="{cx}" cy="{cy}" r="3.5" fill="#fff"/>')

def splice_tbc(cx, cy):
    return (f'<rect x="{cx-16}" y="{cy-9}" width="32" height="18" rx="3" fill="#fff" stroke="#8a93a6" stroke-dasharray="3 2"/>'
            + txt(cx, cy + 4, "TBC", 8, "#5a6375", 700))

# ---------------------------------------------------------------- Molex EXTreme Guardian HD boards (Dec 2026)
def molex_board(x, y, w, h, power=(), sig=(5, 3), vertical=False, dashed=True, split=None):
    """Small PCB carrying a Molex EXTreme Guardian HD connector (pictorial, not pin-accurate).
    power: list of (cx, cy) centres of the 130 A power contacts; sig: (cols, rows) signal grid placed
    in the free part of the housing; split: y (or x) of the mating line (plug | receptacle)."""
    da = ' stroke-dasharray="5 3"' if dashed else ""
    o = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="#1f6b45" stroke="#0e3b25" stroke-width="1.4"{da}/>',
         f'<rect x="{x+5}" y="{y+5}" width="{w-10}" height="{h-10}" rx="4" fill="#23262d" stroke="#0b0c0f" stroke-width="1"/>']
    for cx, cy in power:
        pw, ph = (14, 20) if vertical else (12, 18)
        if vertical: pw, ph = 26, 12
        o.append(f'<rect x="{cx-pw/2:.1f}" y="{cy-ph/2:.1f}" width="{pw}" height="{ph}" rx="2" fill="#d08a3c" stroke="#6a4512" stroke-width="1"/>')
    return "".join(o)

def molex_grid(x0, y0, cols, rows, dx=7, dy=7):
    return "".join(f'<circle cx="{x0+i*dx:.1f}" cy="{y0+j*dy:.1f}" r="1.9" fill="#d9a441"/>' for i in range(cols) for j in range(rows))

def molex_key(cx, cy):
    return (molex_board(cx - 26, cy - 12, 52, 24, [(cx - 15, cy), (cx + 15, cy)], dashed=False)
            + molex_grid(cx - 7, cy - 5, 3, 3, 7, 5))
