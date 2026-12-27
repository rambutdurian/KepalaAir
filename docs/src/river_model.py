"""Printable build sheet for the river and waterfall test model.

    python docs/src/river_model.py out.html

Print the page to PDF (A4 landscape) to get docs/river_model.pdf.
All drawing coordinates are millimetres on the real model.
"""
import sys

BOARD, CARD, WATER, RED, KRAFT, GREEN = "#8fcad3", "#e9b44c", "#5b9fd6", "#c8323c", "#d8b88f", "#8db36a"
o = []


def rect(x, y, w, h, fill, extra=""):
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="#333" stroke-width="1.2" {extra}/>')


def text(x, y, s, size=15, anchor="start", color="#222", weight="normal"):
    o.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{s}</text>')


def dim(x1, y1, x2, y2, s, dx=0, dy=-5, anchor="middle"):
    o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#444" stroke-width="1" marker-start="url(#a)" marker-end="url(#a)"/>')
    text((x1 + x2) / 2 + dx, (y1 + y2) / 2 + dy, s, 14, anchor, "#111", "bold")


def flow(d):
    o.append(f'<path d="{d}" fill="none" stroke="#1f6fb2" stroke-width="5" marker-end="url(#f)" opacity=".85"/>')


def svg(vb, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" font-family="Arial, sans-serif"><defs>'
            '<marker id="a" viewBox="0 0 8 8" refX="4" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M4 0V8" stroke="#444"/></marker>'
            '<marker id="f" viewBox="0 0 8 8" refX="5" refY="4" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#1f6fb2"/></marker>'
            f'</defs>{"".join(body)}</svg>')


def top_view():
    """Seen from above; the front of the model is at the bottom of the page."""
    global o
    o = []
    Y = lambda y: 260 - y                       # model y -> page y
    rect(-170, Y(315), 160, 200, KRAFT)
    rect(0, 0, 640, 260, "#d9eff3")
    for x, y, w, h in ((0, 0, 640, 5), (0, 255, 640, 5), (0, 0, 5, 260), (635, 0, 5, 175), (5, 80, 545, 5), (90, 170, 545, 5)):
        rect(x, y, w, h, BOARD)
    rect(600, Y(230), 300, 250, "#eef3f4", 'rx="10"')
    rect(605, Y(225), 202, 240, "#cfe3f4", 'rx="6"')
    rect(810, Y(225), 85, 240, GREEN, 'rx="6"')
    rect(635, Y(260), 5, 175, BOARD)
    rect(-95, Y(270), 115, 110, "#bfe0e6")
    rect(-45, Y(265), 5, 100, CARD)
    o.append(f'<circle cx="-67.5" cy="{Y(215)}" r="17" fill="#fff" stroke="#333"/>')
    rect(-37, Y(265), 20, 4, RED); rect(-11, Y(265), 20, 4, RED); rect(20, Y(235), 25, 40, BOARD)
    rect(787, Y(226), 20, 4, RED)
    flow(f"M50 {Y(215)} H575 Q592 {Y(215)} 592 {Y(180)} T560 {Y(130)} H80 Q45 {Y(130)} 45 {Y(90)} T80 {Y(45)} H690")
    for t, y in (("run 1", 215), ("run 2", 130), ("run 3", 45)):
        text(300, Y(y) - 10, t, 14, "middle", "#1f4f7a")
    text(-67.5, Y(215) + 34, "bottle", 13, "middle"); text(-90, -62, "stand", 13)
    text(655, Y(45) - 12, "waterfall", 14, "start", "#1f4f7a", "bold")
    text(852, 135, "picnic", 14, "middle"); text(852, 152, "bank", 14, "middle"); text(797, 25, "WL3", 13, "middle", RED, "bold")
    text(-14, Y(278) - 4, "WL1  WL2", 13, "middle", RED, "bold")
    dim(0, 285, 640, 285, "River box: 640 long, 260 wide, walls 50 high", dy=18); text(772, 318, "tray 300 × 250", 14, "middle", "#111", "bold"); dim(918, 30, 918, 280, "250", 8, 5, "start")
    dim(550, 100, 635, 100, "85", dy=16); dim(5, 160, 90, 160, "85"); dim(420, 5, 420, 80, "80", 8, 5, "start")
    text(-170, 200, "Lean the river", 13); text(-170, 216, "2 cm to the front", 13)
    rect(-160, -205, 130, 80, "#f4f1ea", 'rx="8"'); text(-95, -160, "upstream box", 13, "middle")
    rect(690, -205, 130, 80, "#f4f1ea", 'rx="8"'); text(755, -160, "downstream box", 13, "middle")
    dim(400, -125, 400, 0, "keep dry: 12 cm or more", 8, 5, "start")
    return svg("-185 -215 1150 540", o)


def tank_view():
    """Cut through the tank, seen from the front. z grows up."""
    global o
    o = []
    Z = lambda z: 130 - z                       # height above the tank floor -> page y
    rect(-52.5, Z(10), 105, 10, WATER, 'opacity=".6"')
    for x, z, w, h in ((-57.5, 120, 5, 120), (52.5, 120, 5, 90), (52.5, 10, 5, 10), (-57.5, 0, 115, 5)):
        rect(x, Z(z), w, h, BOARD)
    rect(57.5, Z(10), 25, 3, BOARD); rect(-57.5, Z(125), 60, 5, CARD); rect(-7.5, Z(115), 5, 95, CARD)
    o.append(f'<path d="M-44 {Z(100)}V{Z(125)}L-65 {Z(150)}M-16 {Z(100)}V{Z(125)}L5 {Z(150)}" fill="none" stroke="#3b8f6b" stroke-width="2"/>')
    for x, b, n in ((0, 5, "WL1"), (26, 35, "WL2")):
        rect(x, Z(b + 62), 20, 62, "#e9b9bd"); rect(x + 3, Z(b + 40), 14, 40, RED)
        text(x + 10, Z(b + 49), n, 7, "middle", "#111", "bold")
    def d(x1, y1, x2, y2, s, tx, ty, a="start"):
        o.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#444" stroke-width=".7" marker-start="url(#a)" marker-end="url(#a)"/>')
        text(tx, ty, s, 7, a, "#111", "bold")
    d(92, Z(0), 92, Z(35), "WL2 bottom: 35", 96, Z(24)); d(-66, Z(0), -66, Z(120), "120", -69, Z(60), "end")
    o.append(f'<path d="M50 {Z(35)}H94" stroke="#999" stroke-width=".6" stroke-dasharray="3 2"/>')
    text(96, Z(52), "Outlet hole 20 × 20,", 7); text(96, Z(44), "bottom 10 above floor", 7)
    text(96, Z(12), "Spout", 7); text(-5, Z(-14), "WL1 bottom: 5 above the floor", 7, "middle", "#111", "bold")
    text(-5, Z(-25), "Splash card: 45 from left wall, 20 gap below", 7, "middle")
    text(12, Z(138), "Bottle, cap end down", 7, "start", "#2b6e52")
    return svg("-100 -30 300 200", o)


CUT = [("River bed", "640 × 260", 1), ("River long wall", "640 × 50", 2), ("River divider", "545 × 50", 2), ("River left end", "250 × 50", 1),
       ("River right end", "170 × 50", 1), ("Tank floor", "115 × 110", 1), ("Tank long wall", "120 × 115", 2),
       ("Tank end wall (cut the outlet in one)", "120 × 100", 2), ("Spout", "40 × 30", 1), ("Splash card", "100 × 95", 1), ("Bottle guide (34 mm hole)", "110 × 60", 1)]
STEPS = ["Cut all the pieces. One board, 900 × 600 mm, 5 mm thick, is enough. Cut away from your fingers.",
         "Glue the river walls on the bed, then the two dividers. Leave run 3 open at the right: that is the waterfall.",
         "Glue the tank. Seal every inside corner of the river and tank with hot glue, then waterproof tape.",
         "Stand the river on books: 160 mm at the front, 175 mm at the back. Put the tank on a 240 mm stack at the left, outlet over run 1.",
         "Glue in the splash card, then WL1 and WL2. Cover the pins and solder of WL1 with hot glue, because the surge can reach them. Keep the bare lines clean.",
         "Put the tray under the waterfall. Glue in the picnic bank (cardboard wrapped in tape, 240 × 85 × 25 mm) and WL3, bottom edge 21 mm above the tray floor.",
         "Fill the tray to 16 mm. Cut the bottom off a 1.5 L bottle and tape the edge.",
         "<b>Test with water only first.</b> Look for leaks. The tank should climb past 45 mm and must not overflow.",
         "Only then add the electronics, in lidded boxes behind the river and raised 12 cm. Fix the rain plate near the tank, tilted about 30 degrees. Let wires hang in a low loop first. Use a power bank or battery near the water.",
         "Do the calibration in docs/calibration.md with the outlet taped shut, then remove the tape."]
TESTS = [("Sudden surge", "Full bottle, take the cap off", "Red light, siren, flag up before WL3 gets wet", 10),
         ("Slow pour", "Same bottle, cap on, one 5 mm hole in the cap", "No surge", 5), ("Splash", "Flick water at WL1 and WL2", "No surge", 5),
         ("Still high water", "Tape the outlet, fill slowly to 4 cm above the floor", "Yellow light, no surge", 5),
         ("Upstream unplugged", "Switch off the upstream board", "Dashboard shows it offline, no false all-clear", 1)]


def page():
    cut = "".join(f"<tr><td>{n}</td><td>{s}</td><td>{c}</td></tr>" for n, s, c in CUT)
    tests = "".join(f"<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td><td>{n}</td><td></td><td></td></tr>" for a, b, c, n in TESTS)
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>River and waterfall test model</title><style>
@page{{size:A4 landscape;margin:10mm}}body{{font:11.5px/1.4 Arial,sans-serif;color:#222;margin:0}}h1{{font-size:20px;margin:0 0 2px}}h2{{font-size:14px;margin:8px 0 4px}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #aaa;padding:3px 6px;text-align:left;vertical-align:top}}th{{background:#e8f1f3}}
.p{{break-after:page}}.r{{display:flex;gap:14px}}.r>div{{flex:1}}li{{margin:3px 0}}svg{{width:100%;display:block}}</style>
<div class="p"><h1>River and waterfall test model</h1><div>All sizes in mm. The surge starts in the tank, runs about 1.9 m through the zigzag, then falls into the picnic tray.</div>
<div style="width:86%;margin:auto">{top_view()}</div></div>
<div class="p"><div class="r"><div style="flex:1.25"><h2>Tank, cut open (seen from the front)</h2>{tank_view()}</div>
<div><h2>Pieces to cut</h2><table><tr><th>Piece</th><th>Size (mm)</th><th>How many</th></tr>{cut}</table>
<h2>Other things</h2>Food tray about 300 × 250 × 60, 1.5 L bottle with cap, hot glue, waterproof tape, books or boxes, two lidded food containers, toy people, skewer and card for the flag, bucket, towel.</div></div></div>
<div><div class="r"><div><h2>Build it</h2><ol style="padding-left:18px;margin:0">{"".join(f"<li>{s}</li>" for s in STEPS)}</ol></div></div>
<h2>Tests to do (write your own results)</h2><table><tr><th>Test</th><th>How</th><th>Should happen</th><th>Times</th><th style="width:14%">How many passed</th><th style="width:20%">Notes, seconds of warning</th></tr>{tests}</table>
<p>After each surge, scoop about 1.1 L out of the tray, back to 16 mm, and wait 60 s before the next one.</p>
<p>The sizes were worked out with the project's detection code and simple flow formulas. Real glue, strips and pouring will differ, so if the surge is missed, pour faster or tape over part of the outlet. If the tank nearly overflows, make the outlet 5 mm wider.</p></div></html>"""


if __name__ == "__main__":
    open(sys.argv[1], "w", encoding="utf-8").write(page())
