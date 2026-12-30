"""Printable one-page plan for the simple river test model (jar, books and tray).

    python docs/src/simple_model.py out.html [out.svg]

Print the page to PDF (A4 landscape) to get docs/simple_model.pdf.
Drawing coordinates are millimetres on the real model, seen from the front.
"""
import sys

RED, WATER = "#c8323c", "#8cc4ea"
o = []


def rect(x, z, w, h, fill, extra=""):
    o.append(f'<rect x="{x}" y="{-z - h}" width="{w}" height="{h}" fill="{fill}" stroke="#333" stroke-width="1" {extra}/>')


def text(x, z, s, size=10, anchor="start", color="#222", weight="normal"):
    o.append(f'<text x="{x}" y="{-z}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{s}</text>')


def line(x1, z1, x2, z2, extra='stroke="#555" stroke-width=".7"'):
    o.append(f'<line x1="{x1}" y1="{-z1}" x2="{x2}" y2="{-z2}" {extra}/>')


def side_view():
    o.clear()
    for i, c in enumerate(("#3f6f8c", "#c9673f", "#e3b455", "#5f8f6b")):
        rect(-190 + 6 * (i % 2), 25 * i, 190 - 6 * (i % 2), 25, c)
    text(-95, 38, "books in a plastic bag", 10, "middle", "#fff", "bold")
    rect(-112, 100, 124, 150, "#eef8fa")
    rect(-110, 102, 120, 10, WATER, 'style="stroke:none"')
    rect(-110, 112, 120, 48, WATER, 'opacity=".35" style="stroke:none"')
    rect(-72, 102, 4, 160, "#f3d26b")
    rect(-68, 107, 5, 62, RED)
    rect(-77, 137, 5, 62, RED)
    rect(9, 112, 4, 10, "#fff")
    rect(5, 0, 300, 60, "#f1f5f6")
    rect(9, 4, 292, 10, WATER, 'style="stroke:none"')
    rect(35, 4, 100, 22, "#f0b545")
    rect(205, 4, 85, 18, "#7fa65a")
    rect(170, 19, 6, 62, RED)
    for x in (230, 250, 268):
        o.append(f'<path d="M{x-6} -22L{x-2} -46H{x+2}L{x+6} -22Z" fill="#d9a679" stroke="#333" stroke-width=".6"/><circle cx="{x}" cy="-50" r="5" fill="#d9a679" stroke="#333" stroke-width=".6"/>')
    o.append('<path d="M12 -117Q75 -112 90 -28" fill="none" stroke="#1f6fb2" stroke-width="5" opacity=".8"/>')
    # labels
    text(-122, 178, "WL2", 11, "end", RED, "bold"); line(-120, 181, -78, 170)
    text(-122, 124, "WL1", 11, "end", RED, "bold"); line(-120, 127, -64, 125)
    text(-122, 232, "ruler taped", 10, "end"); text(-122, 220, "to the rim", 10, "end"); line(-120, 228, -73, 235)
    text(-50, 262, "pour here, away from the strips", 10, "start", "#1f4f7a", "bold")
    o.append('<path d="M-25 -256V-215" stroke="#1f6fb2" stroke-width="3" marker-end="url(#f)"/>')
    text(28, 205, "Jar: 12 cm wide, 15 cm tall", 10, weight="bold"); text(28, 192, "(11 to 13 cm wide is fine)", 10)
    text(28, 170, "One 10 mm hole, middle", 10, weight="bold"); text(28, 158, "15 mm above the inside floor", 10, weight="bold"); line(28, 154, 14, 121)
    text(100, 100, "the waterfall", 10, "start", "#1f4f7a", "bold")
    text(85, 12, "wet sponge", 9, "middle")
    text(181, 84, "WL3", 11, "start", RED, "bold")
    text(247, 10, "picnic bank", 9, "middle", "#fff")
    text(155, -13, "Food tray, about 30 × 25 × 6 cm, with 1 cm of water", 10, "middle", weight="bold")
    text(-198, 48, "10 cm", 10, "end", weight="bold"); line(-194, 0, -194, 100)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="-240 -278 560 300" font-family="Arial, sans-serif"><defs>'
            '<marker id="f" viewBox="0 0 8 8" refX="5" refY="4" markerWidth="4" markerHeight="4" orient="auto"><path d="M0 0L8 4L0 8z" fill="#1f6fb2"/></marker>'
            f'</defs><rect x="-240" y="-278" width="560" height="300" fill="#fff"/>{"".join(o)}</svg>')


STEPS = ["Drill <b>one 10 mm hole</b> in the jar, its middle 15 mm above the inside floor. Put tape on the spot and drill slowly.",
         "Put the books in a plastic bag. Stand the jar on them with the hole facing out and its edge 1 cm past the books.",
         "Push the tray against the books. Put in the wet sponge and tape down a flat box as the picnic bank.",
         "Fill the jar until it drips from the hole. Fill the tray 1 cm deep. <b>Test with water only</b>, and move the sponge to where the water lands.",
         "Stick WL1 on the front of the ruler, bottom edge 5 mm up. Stick WL2 on the back, bottom edge 35 mm up. Cover the pins and solder with hot glue.",
         "Stand the ruler in the jar and tape it to the rim. Stick WL3 on the tray wall, bottom edge 15 mm above the floor.",
         "Put the electronics in the two dry boxes behind, raised up. Use a battery or power bank, and let the wires hang in a low loop."]
TESTS = [("Sudden surge", "Pour 600 mL from a jug in about 2 s", "Red light, siren and flag before WL3 gets wet", 10),
         ("Slow pour", "Pour 200 mL over 10 to 15 s", "No surge", 5), ("Splash", "Flick water at WL1 and WL2", "No surge", 5),
         ("Still high water", "Tape over the hole, fill slowly to 4 cm", "Yellow light, no surge", 5),
         ("Upstream off", "Switch off the upstream board", "Dashboard shows it offline, no false all-clear", 1)]


def page():
    tests = "".join(f"<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td><td>{n}</td><td></td><td></td></tr>" for a, b, c, n in TESTS)
    return f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>Simple river model</title><style>
@page{{size:A4 landscape;margin:9mm}}body{{font:11px/1.35 Arial,sans-serif;color:#222;margin:0}}h1{{font-size:19px;margin:0}}h2{{font-size:13px;margin:6px 0 3px}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #aaa;padding:3px 6px;text-align:left}}th{{background:#e8f1f3}}
.r{{display:flex;gap:14px}}li{{margin:3px 0}}svg{{width:100%;display:block}}p{{margin:5px 0}}</style>
<h1>Simple river model: a jar, some books and a tray</h1>
<div class="r"><div style="flex:1.45">{side_view()}</div>
<div style="flex:1"><h2>Things to get</h2>Round clear food jar (cookie jar), books or a firm box, food tray, kitchen sponge, 15 cm plastic ruler, flat box for the bank, 600 mL water bottle to measure with, jug, toy people, tape or hot glue, plastic bag, towel, two lidded food containers.
<h2>Build it</h2><ol style="padding-left:18px;margin:0">{"".join(f"<li>{s}</li>" for s in STEPS)}</ol></div></div>
<h2>Tests (write your own results)</h2><table><tr><th>Test</th><th>How</th><th>Should happen</th><th>Times</th><th style="width:12%">How many passed</th><th style="width:20%">Notes, seconds of warning</th></tr>{tests}</table>
<p><b>Between surges:</b> scoop the tray back down to 1 cm and wait 60 s. <b>If the surge is missed:</b> pour faster, or use a narrower jar.</p>
<p>Calculated with the project's detection code, not measured yet: 600 mL in 2 s lifts the jar water to about 6 cm, is detected about 1 s after pouring starts, and reaches WL3 about 6 to 7 s after that.</p></html>"""


if __name__ == "__main__":
    open(sys.argv[1], "w", encoding="utf-8").write(page())
    if len(sys.argv) > 2:
        open(sys.argv[2], "w", encoding="utf-8").write(side_view())
