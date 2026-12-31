"""Draw the KepalaAir breadboard wiring pictures as SVG (lab-sheet style).

usage: python docs/src/breadboard.py docs/img
The WIRES lists are the single source for the pictures; tests at the bottom compare
them with the pin numbers in firmware/*/include/config.h before anything is written.
"""
import re
import sys
from pathlib import Path

RED, BLK, BLU, GRN, ORG, YEL = "#e3202b", "#111111", "#1f3fe0", "#159a5b", "#f0861a", "#d9a400"
P = 30                       # one breadboard hole = 30 units
X0, Y0 = 620, 150            # breadboard origin
LANE = 170                   # space between a rail and column A / J (room for jumper lanes)
COLS = "ABCDEFGHIJ"
AX = X0 + 95 + LANE          # x of column A
GAP = 2 * P                  # centre gap: E to F = 3 holes
BW = (AX + 11 * P + LANE + 95) - X0


def cx(c):
    i = COLS.index(c)
    return AX + i * P + (GAP if i > 4 else 0)


def ry(r):
    return Y0 + 60 + (r - 1) * P


RAIL = {"L+": X0 + 32, "L-": X0 + 68, "R+": X0 + BW - 68, "R-": X0 + BW - 32}


class Svg:
    def __init__(self, w, h):
        self.w, self.h, self.o = w, h, []

    def a(self, s):
        self.o.append(s)

    def rect(self, x, y, w, h, fill="#fff", stroke="none", sw=1, rx=0, extra=""):
        self.a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')

    def circ(self, x, y, r, fill, stroke="none", sw=1):
        self.a(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def text(self, x, y, s, size=17, fill="#222", anchor="middle", weight=500, rot=None, bg=False):
        t = f' transform="rotate({rot} {x} {y})"' if rot is not None else ""
        s = str(s).replace("&", "&amp;").replace("<", "&lt;")
        if bg:
            w = size * 0.68 * len(s)
            self.rect(x - {"start": 3, "middle": w / 2, "end": w}[anchor], y - size, w + 4, size * 1.35, "#fdfdfb")
        self.a(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"{t}>{s}</text>')

    def line(self, pts, color, sw=6, dash=""):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        self.a(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{sw + 5}" stroke-linejoin="round"/>')
        self.a(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round" {dash}/>')

    def end(self, x, y, color):
        self.circ(x, y, 7, color, "#fff", 2)

    def save(self, path):
        path.write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
            f'font-family="Inter, Arial, sans-serif"><rect width="100%" height="100%" fill="#fff"/>' + "\n".join(self.o) + "</svg>")


# ------------------------------------------------------------------ shared drawing
def breadboard(s, lplus, rplus):
    h = 60 + 30 * P + 40
    s.rect(X0, Y0, BW, h, "#fdfdfb", "#8a8a8a", 2, 8)
    s.rect(cx("E") + P * 0.9, Y0 + 2, GAP + P - P * 1.8, h - 4, "#dcdcdc")
    for k, x in RAIL.items():
        plus = k[1] == "+"
        lx = x - 17 if k in ("L+", "R+") else x + 17
        s.line([(lx, ry(1) - 8), (lx, ry(30) + 8)], "#d23" if plus else "#2a9fe0", 3)
        s.text(x, ry(1) - 26, "+" if plus else "–", 26, "#d23" if plus else "#2a7fd0", weight=700)
        for r in range(1, 31):
            if r % 6 != 3:
                s.rect(x - 4, ry(r) - 4, 8, 8, "#333")
    for r in range(1, 31):
        for c in COLS:
            s.rect(cx(c) - 4, ry(r) - 4, 8, 8, "#333")
        s.text(cx("A") - 17, ry(r) + 5, r, 13, "#777", "end")
        s.text(cx("J") + 17, ry(r) + 5, r, 13, "#777", "start")
    for c in COLS:
        s.text(cx(c), ry(30) + 30, c, 14, "#777")
        s.text(cx(c), ry(1) - 24, c, 14, "#777")
    for k, t in (("L+", lplus), ("R+", rplus)):
        if t:
            mid = RAIL[k] + 18
            s.rect(mid - 52, Y0 - 34, 104, 26, "#d23", rx=5)
            s.text(mid, Y0 - 15, t, 16, "#fff", weight=700)


def board(s, name, sub, cl, cr, left, right, used, y_top, y_bot, fill, first_right=1):
    x1, x2 = cx(cl) - 16, cx(cr) + 16
    s.rect(x1, y_top, x2 - x1, y_bot - y_top, fill, "#222", 2, 14)
    m = (x1 + x2) / 2
    s.rect(m - 34, y_top - 24, 68, 52, "#c9ccd1", "#777", 2, 8)
    s.text(m, y_top + 8, "USB", 15, "#333", weight=700)
    for side, pins, c, start in ((0, left, cl, 1), (1, right, cr, first_right)):
        for i, p in enumerate(pins):
            y = ry(start + i)
            on = p in used[side]
            s.circ(cx(c), y, 8, "#ffd24a" if on else "#e9e9e9", "#555", 2)
            tx = cx(c) + (14 if side == 0 else -14)
            s.text(tx, y + 6, p, 16, "#ffe27a" if on else "#fff", "start" if side == 0 else "end", 800 if on else 500)
    return m


def feather(s, used_l, used_r):
    m = board(s, "", "", "C", "I", F_L, F_R, (used_l, used_r),
              ry(1) - 45, ry(21) + 12, "#5b1a55", 5)
    s.text(m, ry(18), "MAKER FEATHER", 17, "#fff", weight=800)
    s.text(m, ry(19), "AIoT S3", 17, "#fff", weight=800)
    s.rect(m - 20, ry(15), 40, 36, "#fff", "#999", 1, 4)
    s.circ(m, ry(15) + 18, 13, "#ffd800")
    s.circ(m - 38, ry(12), 15, "#e8e4d0", "#999", 2)
    s.text(m - 38, ry(13) + 4, "#3 button", 13, "#fff", weight=700)
    return m


def wire(s, pts, color, label=None, at=None):
    s.line(pts, color)
    s.end(*pts[0], color)
    s.end(*pts[-1], color)
    if label:
        x, y = at
        w = 10.2 * len(label) + 12
        s.rect(x - w / 2, y - 12, w, 24, "#fff")
        s.text(x, y + 6, label, 16, color, weight=700)


def header(s, title, sub):
    s.text(s.w / 2, 46, title, 34, "#111", weight=800)
    s.text(s.w / 2, 80, sub, 19, "#555")


def strip(s, x, y, name, note, flip=False):
    """Water-level strip; pins on the side that faces the breadboard. Returns pin points S, +, -."""
    s.rect(x, y, 250, 96, "#c62828", "#7f1616", 2, 6)
    for i in range(8):
        lx = x + (18 if not flip else 82)
        s.rect(lx, y + 12 + i * 9.6, 150, 4, "#e8c27a")
    px = x + 250 if not flip else x
    pins = {}
    for i, n in enumerate(("S", "+", "–")):
        yy = y + 20 + i * 28
        s.rect(px - 4 if not flip else px - 14, yy - 3, 18, 6, "#bbb")
        s.text(px - 22 if not flip else px + 22, yy + 7, n, 20, "#fff", weight=800)
        pins[n] = (px + 14 if not flip else px - 14, yy)
    s.text(x + 125, y - 32, name, 21, "#111", weight=800)
    s.text(x + 125, y - 10, note, 15, "#555")
    return pins


def notes(s, x, y, w, title, items, color="#333", bg="#f6f7f9"):
    h = 48 + sum(23 * len(i) + 9 for i in items)
    s.rect(x, y, w, h, bg, color, 1.6, 10)
    s.text(x + 18, y + 31, title, 19, color, "start", 800)
    yy = y + 58
    for it in items:
        s.circ(x + 24, yy - 5, 3.5, color)
        for ln in it:
            s.text(x + 38, yy, ln, 16.5, "#222", "start")
            yy += 23
        yy += 9
    return y + h


# ------------------------------------------------------------------ wire tables (part, part pin, board pin, hole)
UP_WIRES = [
    ("WL1 (lower strip)", "S", "A4", "A9", "PIN_WL1_SIG"), ("WL1 (lower strip)", "+", "SCK", "A11", "PIN_WL1_PWR"),
    ("WL2 (upper strip)", "S", "A3", "A8", "PIN_WL2_SIG"), ("WL2 (upper strip)", "+", "MI", "A13", "PIN_WL2_PWR"),
    ("Raindrop module", "AO", "A2", "A7", "PIN_RAIN_SIG"), ("Raindrop module", "VCC", "MO", "A12", "PIN_RAIN_PWR"),
    ("DS3231 RTC", "SCL", "SCL", "J15", "PIN_I2C_SCL"), ("DS3231 RTC", "SDA", "SDA", "J16", "PIN_I2C_SDA"),
]
DN_WIRES = [
    ("WL3", "S", "A0", "A5", "PIN_WL3_SIG"), ("WL3", "+", "A1", "A6", "PIN_WL3_PWR"),
    ("Servo", "signal", "SCK", "A11", "PIN_SERVO"), ("Green LED", "+", "MI", "A13", "PIN_LED_GREEN"),
    ("Yellow LED", "+", "RX", "A14", "PIN_LED_YELLOW"), ("Red LED", "+", "TX", "A15", "PIN_LED_RED"),
    ("MANUAL button", "leg", "14", "J8", "PIN_BTN_MANUAL"), ("Siren", "1k", "21", "J9", "PIN_SIREN"),
]
# header order with the USB connector at the top (Cytron datasheet figure 3); both nodes use this board
F_L = "RST 3V3 VP GND A0 A1 A2 A3 A4 A5 SCK MO MI RX TX DBG".split()
F_R = "BAT EN USB 14 21 47 48 38 39 40 SCL SDA".split()          # starts at row 5
F_GPIO = {"14": 14, "21": 21} | dict(A0=10, A1=9, A2=6, A3=5, A4=4, A5=7, SCK=17, MO=8, MI=18, RX=16, TX=15, SCL=41, SDA=42)


def check(root):
    l, r, first = F_L, F_R, 5
    for node, wires in (("upstream", UP_WIRES), ("downstream", DN_WIRES)):
        cfg = dict(re.findall(r"#define\s+(PIN_\w+)\s+(\d+)", (root / f"firmware/{node}/include/config.h").read_text()))
        for part, pin, label, hole, macro in wires:
            assert F_GPIO[label] == int(cfg[macro]), (part, label, macro)
            row = int(hole[1:])
            assert (l[row - 1] if hole[0] == "A" else r[row - first]) == label, (part, hole, label)
        print(f"{node}: {len(wires)} signal/power wires match config.h and the header order")


# ------------------------------------------------------------------ upstream
def upstream():
    s = Svg(1960, 1480)
    header(s, "UPSTREAM NODE: full breadboard wiring", "Maker Feather AIoT S3  •  USB at the top, same as the lab picture")
    breadboard(s, "3V3", "3V3")
    feather(s, {w[2] for w in UP_WIRES} | {"3V3", "GND"}, {"SCL", "SDA"})

    a = cx("A")
    Lm, Lp, Rp, Rm = RAIL["L-"], RAIL["L+"], RAIL["R+"], RAIL["R-"]
    # power
    wire(s, [(a, ry(4)), (Lm, ry(4))], BLK)
    wire(s, [(a, ry(2)), (Lp, ry(2))], RED)

    w1 = strip(s, 60, 215, "WL1 water-level strip", "LOWER strip")
    w2 = strip(s, 60, 455, "WL2 water-level strip", "UPPER strip, 3 cm higher than WL1")

    def run(pin, vx, y, tx, color, label):
        wire(s, [pin, (vx, pin[1]), (vx, y), (tx, y)], color, label, (560, y))
    run(w1["S"], 500, ry(9), a, BLU, "S")
    run(w1["+"], 475, ry(11), a, RED, "+")
    run(w1["–"], 450, ry(5), Lm, BLK, "–")
    run(w2["S"], 425, ry(8), a, BLU, "S")
    run(w2["+"], 400, ry(13), a, RED, "+")
    run(w2["–"], 375, ry(16), Lm, BLK, "–")

    # raindrop: plate + LM393 board
    s.text(200, 768, "Raindrop sensor", 21, "#111", weight=800)
    s.text(200, 790, "plate + small blue module", 15, "#555")
    s.rect(40, 810, 150, 190, "#b9805f", "#222", 6, 6)
    for i in range(8):
        s.rect(56, 830 + i * 20, 118, 7, "#6e3b22")
    s.rect(250, 830, 110, 150, "#1d55a5", "#0d2d5c", 2, 6)
    s.rect(262, 880, 34, 34, "#3f8ff0", "#fff", 2, 3)
    s.circ(279, 897, 8, "#eee")
    s.line([(196, 870), (250, 870)], ORG, 4)
    s.line([(196, 890), (250, 890)], GRN, 4)
    rp = {}
    for i, n in enumerate(("AO", "DO", "GND", "VCC")):
        y = 848 + i * 36
        s.rect(358, y - 3, 16, 6, "#bbb")
        s.text(352, y + 6, n, 15, "#fff", "end", 700)
        rp[n] = (374, y)
    s.text(384, rp["DO"][1] + 5, "leave empty", 13, "#888", "start")
    wire(s, [rp["AO"], (525, rp["AO"][1]), (525, ry(7)), (a, ry(7))], BLU, "AO", (562, ry(7)))
    wire(s, [rp["VCC"], (547, rp["VCC"][1]), (547, ry(12)), (a, ry(12))], RED, "VCC", (590, ry(12)))
    wire(s, [rp["GND"], (450, rp["GND"][1]), (450, ry(25)), (Lm, ry(25))], BLK, "GND", (590, ry(25)))

    # RTC (right)
    x = 1620
    s.text(x + 120, 560, "DS3231 RTC", 21, "#111", weight=800)
    s.text(x + 120, 582, "with coin cell", 15, "#555")
    s.rect(x, 598, 240, 200, "#1b4f9c", "#0d2d5c", 2, 8)
    s.circ(x + 160, 698, 62, "#cfd3d8", "#888", 3)
    s.text(x + 160, 704, "CR2032", 16, "#555", weight=700)
    dp = {}
    for i, n in enumerate(("SCL", "SDA", "VCC", "GND")):
        y = 630 + i * 40
        s.rect(x - 14, y - 3, 18, 6, "#bbb")
        s.text(x + 10, y + 6, n, 16, "#fff", "start", 700)
        dp[n] = (x - 14, y)
    j = cx("J")
    wire(s, [dp["SCL"], (j, dp["SCL"][1])], GRN, "SCL", (1530, ry(15)))
    wire(s, [dp["SDA"], (1578, dp["SDA"][1]), (1578, ry(16)), (j, ry(16))], BLU, "SDA", (1530, ry(16)))
    wire(s, [dp["VCC"], (1578, dp["VCC"][1]), (1578, ry(17)), (Rp, ry(17))], RED, "VCC", (1530, ry(17)))
    wire(s, [dp["GND"], (Rm, dp["GND"][1])], BLK, "GND", (1530, dp["GND"][1]))

    # rail links, like the black link in the lab picture
    yb = ry(29)
    for k1, k2, c, dy in (("L+", "R+", RED, 130), ("L-", "R-", BLK, 185)):
        x1, x2 = RAIL[k1], RAIL[k2]
        d = f"M{x1} {yb} C{x1} {yb + dy}, {x2} {yb + dy}, {x2} {yb}"
        s.a(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="11"/><path d="{d}" fill="none" stroke="{c}" stroke-width="6"/>')
        s.end(x1, yb, c)
        s.end(x2, yb, c)

    notes(s, 1540, 150, 395, "Read this first", [
        ["Red rails here are 3V3, NOT 5V. The lab", "picture used the USB pin (5V). Do not", "copy that wire for this node."],
        ["WL1, WL2 and rain get their + from a", "GPIO pin (SCK, MI, MO), not from the", "red rail. The code turns them on only", "while reading."],
        ["Build with the USB cable unplugged."]], "#b3261e", "#fff5f4")
    notes(s, 1540, 850, 395, "Already on the board (no wires)", [
        ["RGB light, buzzer, user button (#3)"], ["Slide the mute switch so the buzzer", "is not muted."]], "#5b1a55", "#faf5fa")
    notes(s, 60, 1290, 1875, "Power and check", [
        ["Power: USB-C power bank. Total: 8 wires to GPIO pins, 5 GND/3V3 wires from the parts, 2 wires from the board to the rails, 2 rail links."],
        ["Before plugging in: use the multimeter's beep mode between any red rail hole and any blue rail hole. A long beep means a short: find it first."]], "#333")
    return s


# ------------------------------------------------------------------ downstream
def resistor(s, x1, y1, x2, y2, bands, label=None, lp=None):
    s.a(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#888" stroke-width="4"/>')
    v = x1 == x2
    mx, my = (x1 if v else x2 + 48), (y1 + y2) / 2
    w, h = (14, 46) if v else (46, 14)
    s.rect(mx - w / 2, my - h / 2, w, h, "#e9cfa0", "#8b6b36", 1.5, 6)
    for i, b in enumerate(bands):
        o = -15 + i * 10
        s.rect(*((mx - 7, my + o - 2, 14, 4) if v else (mx + o - 2, my - 7, 4, 14)), b)
    s.end(x1, y1, "#888")
    s.end(x2, y2, "#888")


def downstream():
    s = Svg(1960, 1600)
    header(s, "DOWNSTREAM NODE: full breadboard wiring", "Second Maker Feather AIoT S3  •  USB at the top, same as the lab picture")
    breadboard(s, "SERVO 5V", "USB 5V")
    feather(s, {w[2] for w in DN_WIRES} | {"GND"}, {"USB", "14", "21"})

    a, j = cx("A"), cx("J")
    Lm, Lp, Rp, Rm = RAIL["L-"], RAIL["L+"], RAIL["R+"], RAIL["R-"]
    wire(s, [(a, ry(4)), (Lm, ry(4))], BLK)
    wire(s, [(j, ry(7)), (Rp, ry(7))], RED)

    # ---- WL3
    w3 = strip(s, 60, 215, "WL3 water-level strip", "at the picnic area edge")
    wire(s, [w3["S"], (500, w3["S"][1]), (500, ry(5)), (a, ry(5))], BLU, "S", (560, ry(5)))
    wire(s, [w3["+"], (475, w3["+"][1]), (475, ry(6)), (a, ry(6))], RED, "+", (560, ry(6)))
    wire(s, [w3["–"], (450, w3["–"][1]), (450, ry(8)), (Lm, ry(8))], BLK, "–", (560, ry(8)))

    # ---- LEDs: + leg row gets the GPIO wire, - leg row goes through 220R to the blue rail
    for lr, col, colour, dark, name in ((22, "B", "#ff3b30", "#a11", "RED"), (24, "D", "#ffd60a", "#a80", "YELLOW"),
                                        (26, "B", "#34c759", "#161", "GREEN")):
        rail_row = lr + 1 if (lr + 1) % 6 != 3 else lr + 2
        resistor(s, a, ry(lr + 1), Lm, ry(rail_row), ("#c00", "#c00", "#7a4a1a"))
        x, y = cx(col), ry(lr) + P / 2
        s.a(f'<line x1="{x}" y1="{ry(lr)}" x2="{x}" y2="{ry(lr + 1)}" stroke="#777" stroke-width="5"/>')
        s.circ(x, y, 19, colour, dark, 3)
        s.text(x, ry(lr) + 1, "+", 17, "#111", weight=800)
        s.text(x + 26, y + 5, name, 13, dark, "start", 800, bg=True)
    for pr, lr, c, lx in ((15, 22, ORG, a - 40), (14, 24, YEL, a - 56), (13, 26, GRN, a - 72)):
        wire(s, [(a, ry(pr)), (lx, ry(pr)), (lx, ry(lr)), (a, ry(lr))], c)

    # ---- MANUAL button across the gap
    x1, x2 = cx("E"), cx("F")
    s.rect(x1 + 6, ry(28) - 5, x2 - x1 - 12, 2 * P + 10, "#2b2f36", "#000", 1, 6)
    for rr in (28, 30):
        for xx in (x1, x2):
            s.circ(xx, ry(rr), 6, "#c9ccd1", "#555", 1.5)
    s.circ((x1 + x2) / 2, ry(29), 19, "#d33", "#fff", 2)
    s.text(x2 + 14, ry(29) + 5, "MANUAL", 14, "#111", "start", 800, bg=True)
    wire(s, [(a, ry(30)), (Lm, ry(30))], BLK)

    # ---- siren: 1k + S9013
    g = cx("G")
    for r in (22, 23, 24):
        s.a(f'<line x1="{g - 26}" y1="{ry(23) + (r - 23) * 14}" x2="{g + 4}" y2="{ry(r)}" stroke="#777" stroke-width="4"/>')
    s.a(f'<path d="M{g - 34} {ry(23) - 26} L{g - 34} {ry(23) + 26} A 28 28 0 0 0 {g - 34} {ry(23) - 26}" fill="#222" stroke="#000"/>')
    for r, n in ((22, "E"), (23, "B"), (24, "C")):
        s.circ(g + 4, ry(r), 5, "#999")
        s.text(g + 20, ry(r) + 5, n, 15, "#111", weight=800, bg=True)
    s.text(cx("F") - 6, ry(25) + 6, "S9013", 14, "#111", "start", 800, bg=True)
    resistor(s, cx("I"), ry(26), cx("I"), ry(23), ("#7a4a1a", "#111", "#c00"))
    s.text(cx("H"), ry(26) + 6, "1k", 15, "#7a5a20", weight=800, bg=True)
    wire(s, [(j, ry(9)), (j + 40, ry(9)), (j + 40, ry(26)), (j, ry(26))], ORG)
    wire(s, [(j, ry(8)), (j + 60, ry(8)), (j + 60, ry(28)), (j, ry(28))], BLU)
    wire(s, [(j, ry(22)), (Rm, ry(22))], BLK)

    # ---- buzzer
    bx, by = 1750, 800
    s.text(bx, by - 88, "Active buzzer (siren)", 21, "#111", weight=800)
    s.circ(bx, by, 68, "#1b1b1b", "#444", 4)
    s.circ(bx, by, 13, "#555")
    s.text(bx - 42, by - 14, "+", 26, "#fff", weight=800)
    s.text(bx - 42, by + 34, "–", 26, "#fff", weight=800)
    wire(s, [(bx - 66, by - 22), (1620, by - 22), (1620, ry(18)), (Rp, ry(18))], RED, "+", (1540, ry(18)))
    wire(s, [(bx - 66, by + 26), (1620, by + 26), (1620, ry(24)), (j, ry(24))], GRN, "–", (1540, ry(24)))

    # ---- servo
    s.text(200, 392, "SG90 servo (flag)", 21, "#111", weight=800)
    s.rect(110, 432, 190, 96, "#2459c9", "#12306f", 2, 8)
    s.rect(84, 456, 242, 18, "#2459c9", "#12306f", 2, 4)
    s.circ(255, 480, 26, "#3d74ea", "#12306f", 2)
    s.rect(247, 410, 16, 78, "#f4f4f4", "#999", 1.5, 8)
    s.text(170, 506, "SG90", 18, "#fff", weight=800)
    sp = [(304, 444 + i * 36) for i in range(3)]
    wire(s, [sp[0], (400, sp[0][1]), (400, ry(11)), (a, ry(11))], ORG, "signal (orange)", (505, ry(11)))
    wire(s, [sp[1], (375, sp[1][1]), (375, ry(13)), (Lp, ry(13))], RED, "+5V (red)", (490, ry(13)))
    wire(s, [sp[2], (350, sp[2][1]), (350, ry(14)), (Lm, ry(14))], BLK, "GND (brown)", (490, ry(14)))

    # ---- capacitor
    ey = ry(18)
    s.text(300, ey - 40, "470 µF capacitor", 19, "#111", weight=800)
    s.rect(230, ey - 28, 130, 76, "#26364f", "#111", 2, 10)
    s.rect(230, ey + 24, 130, 24, "#d5d9e0", "none", 0, 8)
    s.text(295, ey + 42, "stripe = –", 14, "#222", weight=800)
    wire(s, [(362, ey - 14), (430, ey - 14), (430, ry(17)), (Lp, ry(17))], RED, "+", (560, ry(17)))
    wire(s, [(362, ey + 36), (430, ey + 36), (430, ry(20)), (Lm, ry(20))], BLK, "–", (560, ry(20)))

    # ---- servo supply
    py = 905
    s.text(210, py - 14, "Second 5V supply (servo only)", 20, "#111", weight=800)
    s.rect(70, py, 280, 130, "#fff0f0", RED, 3, 12)
    s.text(195, py + 46, "2nd power bank output", 17, "#222", weight=600)
    s.text(195, py + 72, "or 4 × AA battery holder", 17, "#222", weight=600)
    wire(s, [(350, ry(25)), (Lp, ry(25))], RED, "+5V", (490, ry(25)))
    wire(s, [(350, ry(26)), (Lm, ry(26))], BLK, "GND", (490, ry(26)))

    # ---- common ground link only
    yb = ry(29)
    d = f"M{Lm} {yb} C{Lm} {yb + 170}, {Rm} {yb + 170}, {Rm} {yb}"
    s.a(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="11"/><path d="{d}" fill="none" stroke="{BLK}" stroke-width="6"/>')
    s.end(Lm, yb, BLK)
    s.end(Rm, yb, BLK)
    s.text((Lm + Rm) / 2, yb + 158, "common GND (must have: the siren gets its GND through this wire)", 17, "#111", weight=800)

    notes(s, 1540, 150, 395, "Read this first", [
        ["The two RED rails must never touch.", "Left = servo supply. Right = 5V from", "the board's USB pin. Only GND is", "shared."],
        ["Never put 5V on any numbered pin", "or on A0 to A5."],
        ["S9013: flat face looks LEFT, towards", "the LEDs. Legs top to bottom: E, B, C."],
        ["LED: long leg in the + row."],
        ["Build with the USB cable unplugged."]], "#b3261e", "#fff5f4")
    notes(s, 1540, 960, 395, "Already on the board (no wires)", [
        ["TEST button = the user button (#3)"], ["Status light (#2) = ranger has", "acknowledged"]], "#5b1a55", "#faf5fa")
    notes(s, 60, 1290, 1875, "Good to know", [
        ["Buzzer is a 3-pin module (S, +, –)? Skip the S9013 and the 1k. Wire S to pin 21 (J9), + to the right red rail, – to the blue rail."],
        ["Power this board through its USB-C port. The USB pin gives 5V only when a USB cable is connected, so the siren needs it."],
        ["TX, RX, SCK and MI are just the printed names. This node uses them as normal pins."],
        ["Resistor colours: 220 Ω = red red brown (left, for LEDs). 1k = brown black red (right, for the S9013)."]], "#333")
    return s


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    out = Path(sys.argv[1])
    check(root)
    upstream().save(out / "breadboard_upstream.svg")
    downstream().save(out / "breadboard_downstream.svg")
