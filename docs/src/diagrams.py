"""Generate KepalaAir diagrams (architecture, wiring, alert state machine) as PNG + SVG."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = sys.argv[1]

C = dict(up="#2E86AB", down="#C0392B", cloud="#6C5CE7", db="#16A085", web="#E67E22",
         grey="#555555", light="#F4F6F8", pwr="#D62828", gnd="#222222", sig="#1D70B8", i2c="#2A9D8F")


def box(ax, x, y, w, h, title, lines=(), color="#333", fill="white", fs=10, tfs=11, alpha=1.0, lw=1.8, title_color=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15",
                                ec=color, fc=fill, lw=lw, alpha=alpha, zorder=2))
    ax.text(x + w / 2, y + h - 0.28, title, ha="center", va="top", fontsize=tfs, fontweight="bold",
            color=title_color or color, zorder=3)
    for i, ln in enumerate(lines):
        ax.text(x + 0.15, y + h - 0.75 - i * 0.36, ln, ha="left", va="top", fontsize=fs, color="#222", zorder=3)


def arrow(ax, p1, p2, label="", color="#333", rad=0.0, fs=8.5, lpos=0.5, loff=(0, 0.18), both=False, ls="-", lw=1.8):
    a = FancyArrowPatch(p1, p2, arrowstyle="<|-|>" if both else "-|>", mutation_scale=14,
                        connectionstyle=f"arc3,rad={rad}", color=color, lw=lw, ls=ls, zorder=4)
    ax.add_patch(a)
    if label:
        mx = p1[0] + (p2[0] - p1[0]) * lpos + loff[0]
        my = p1[1] + (p2[1] - p1[1]) * lpos + loff[1]
        ax.text(mx, my, label, ha="center", va="bottom", fontsize=fs, color=color, zorder=5,
                bbox=dict(fc="white", ec="none", alpha=0.9, pad=1.5))


def save(fig, name):
    fig.savefig(f"{OUT}/{name}.png", dpi=170, bbox_inches="tight", facecolor="white")
    fig.savefig(f"{OUT}/{name}.svg", bbox_inches="tight", facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- architecture
def architecture():
    fig, ax = plt.subplots(figsize=(18, 11))
    ax.set_xlim(0, 18); ax.set_ylim(0, 11); ax.axis("off")
    ax.text(9, 10.75, "KepalaAir – System Architecture", ha="center", fontsize=18, fontweight="bold")
    ax.text(9, 10.35, "Edge detection upstream  →  MQTT over Wi-Fi  →  GCP Compute Engine VM  →  downstream warning + ranger dashboard",
            ha="center", fontsize=11, color=C["grey"])

    # Upstream site
    box(ax, 0.3, 5.6, 5.0, 4.4, "", fill=C["light"], color=C["up"], lw=1.2)
    ax.text(0.5, 9.8, "UPSTREAM SITE (out of sight)", fontsize=10, color=C["up"], fontweight="bold")
    box(ax, 0.6, 5.85, 4.4, 3.75, "Upstream sensor node", [
        "Cytron Maker Feather AIoT S3 (ESP32-S3)",
        "• WL1 + WL2 water-level strips (stacked)",
        "• Raindrop sensor (rain context)",
        "• DS3231 RTC (timestamps, offline buffer)",
        "• Onboard RGB LED status + buzzer",
        "EDGE: median filter, rise-rate slope,",
        "  local EVACUATE decision, RAM buffer,",
        "  boot_id+seq, NTP/DS3231 time, LWT"], color=C["up"], fs=9)

    # Downstream site
    box(ax, 0.3, 0.3, 5.0, 4.9, "", fill=C["light"], color=C["down"], lw=1.2)
    ax.text(0.5, 5.0, "DOWNSTREAM PICNIC AREA (people here)", fontsize=10, color=C["down"], fontweight="bold")
    box(ax, 0.6, 0.55, 4.4, 4.2, "Downstream warning node", [
        "Second Cytron Maker Feather AIoT S3",
        "• Active buzzer siren (via transistor)",
        "• Red / yellow / green alert LEDs",
        "• SG90 servo evacuation flag",
        "• WL3 arrival probe (surge timestamp)",
        "• Test button + manual-alarm button",
        "• Status LED = ranger acknowledged",
        "Failsafe: broker lost >8 s → OFFLINE; WL3",
        "  high water → local EVACUATE (no cloud)"], color=C["down"], fs=9)

    # GCP VM
    box(ax, 6.75, 0.3, 6.85, 9.7, "", fill="#F3F1FF", color=C["cloud"], lw=1.4)
    ax.text(6.95, 9.75, "GOOGLE CLOUD – Compute Engine VM (Ubuntu, asia-southeast1, static IP)", fontsize=10,
            color=C["cloud"], fontweight="bold")
    box(ax, 7.0, 6.9, 6.2, 2.55, "Mosquitto MQTT broker", [
        "• Port 8883 (TLS) / 1883 local only",
        "• Per-device username + password, ACL file",
        "• Retained alert + status topics, LWT",
        "• Relays edge 'up/surge' straight to downstream"], color=C["cloud"], fs=9)
    box(ax, 7.0, 3.75, 6.2, 2.8, "kepalaair-ingest (Python, paho-mqtt)", [
        "• Validates + stores every message",
        "• Alert state machine:",
        "  hazard + connectivity + ack (separate)",
        "• Heartbeat watchdog (6 s timeout)",
        "• Lead-time + latency calculator",
        "• Publishes authoritative 'alert' (retained)"], color=C["cloud"], fs=9)
    box(ax, 7.0, 0.55, 2.9, 2.85, "MongoDB", [
        "readings", "alerts (incidents)", "node_health", "unique (node,boot_id,seq)"], color=C["db"], fs=9)
    box(ax, 10.2, 0.55, 3.0, 2.85, "kepalaair-api (Flask)", [
        "gunicorn + nginx", "REST /api/...", "SSE /api/stream", "ranger login",
        "ack / clear / test"], color=C["cloud"], fs=9)

    # Dashboard
    box(ax, 14.6, 3.2, 3.1, 5.0, "Ranger dashboard", [
        "Browser (HTML/CSS/JS", "+ Chart.js)", "", "• Live state banner", "• Level + rise-rate chart",
        "• Node health tiles", "• Event history", "• Measured lead time", "• ACK / ALL-CLEAR buttons"],
        color=C["web"], fs=9)
    ax.text(16.15, 2.8, "Park ranger / Bomba\n(laptop or phone)", ha="center", fontsize=9, color=C["web"])

    # arrows: upstream -> broker
    arrow(ax, (5.0, 8.6), (7.0, 8.6), "up/telemetry  up/heartbeat\nup/surge (QoS1)  up/status (LWT)", C["up"], fs=8)
    # broker -> downstream (orthogonal route, x=5.75)
    ax.plot([7.0, 5.75, 5.75], [7.2, 7.2, 4.0], color=C["cloud"], lw=1.8, zorder=4)
    arrow(ax, (5.75, 4.0), (5.0, 4.0), "", C["cloud"])
    ax.text(5.6, 5.6, "alert (retained) · up/surge\ncmd/test", rotation=90, ha="center", va="center",
            fontsize=8, color=C["cloud"], bbox=dict(fc="white", ec="none", pad=1))
    # downstream -> broker (orthogonal route, x=6.3)
    ax.plot([5.0, 6.3, 6.3], [2.4, 2.4, 7.6], color=C["down"], lw=1.8, zorder=4)
    arrow(ax, (6.3, 7.6), (7.0, 7.6), "", C["down"])
    ax.text(6.3, 3.9, "down/event · down/status\ndown/heartbeat", rotation=90, ha="center", va="center",
            fontsize=8, color=C["down"], bbox=dict(fc="white", ec="none", pad=1))
    # broker <-> ingest
    arrow(ax, (9.0, 6.9), (9.0, 6.55), "", C["cloud"], both=True)
    ax.text(9.15, 6.62, "subscribe kepalaair/demo01/#  /  publish alert", fontsize=8, color=C["cloud"])
    # ingest -> mongo
    arrow(ax, (8.4, 3.75), (8.4, 3.4), "", C["db"], both=True)
    # api <-> mongo
    arrow(ax, (10.2, 2.0), (9.9, 2.0), "", C["db"], both=True)
    # api -> broker (ack publish)
    arrow(ax, (12.9, 3.4), (12.9, 6.9), "", C["cloud"], ls="--")
    ax.text(13.0, 6.2, "", fontsize=8, color=C["cloud"], ha="left")
    # api <-> dashboard
    arrow(ax, (13.2, 2.0), (15.4, 3.2), "HTTP: REST + SSE", C["web"], both=True, rad=-0.2, fs=8.5, lpos=0.5, loff=(0.3, -0.15))

    ax.text(0.3, 0.02, "Solid = live data path    Dashed = ranger commands (ranger/ack, ranger/clear, cmd/test)    Fast path: up/surge is relayed by the broker directly so the siren "
            "never waits for the Python service.", fontsize=8.5, color=C["grey"])
    save(fig, "architecture")


# ---------------------------------------------------------------- wiring helpers
def board(ax, x, y, w, h, title, left, right, color):
    """left/right: list of (pin_label, y_index). Returns pin coordinates dict."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1",
                                ec=color, fc="#EEF4F8", lw=2, zorder=2))
    ax.text(x + w / 2, y + h - 0.25, title, ha="center", va="top", fontsize=11, fontweight="bold", color=color, zorder=3)
    pins = {}
    n = max(len(left), len(right))
    step = (h - 1.0) / max(n, 1)
    for i, p in enumerate(left):
        py = y + h - 0.9 - i * step
        ax.plot([x - 0.15, x], [py, py], color="#444", lw=2, zorder=3)
        ax.text(x + 0.08, py, p, va="center", fontsize=8.5, zorder=3)
        pins[p] = (x - 0.15, py)
    for i, p in enumerate(right):
        py = y + h - 0.9 - i * step
        ax.plot([x + w, x + w + 0.15], [py, py], color="#444", lw=2, zorder=3)
        ax.text(x + w - 0.08, py, p, va="center", ha="right", fontsize=8.5, zorder=3)
        pins[p] = (x + w + 0.15, py)
    return pins


def part(ax, x, y, w, h, title, pins, color="#444", note=None):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                ec=color, fc="white", lw=1.6, zorder=2))
    ax.text(x + w / 2, y + h - 0.15, title, ha="center", va="top", fontsize=9, fontweight="bold", color=color, zorder=3)
    if note:
        ax.text(x + w / 2, y + 0.08, note, ha="center", va="bottom", fontsize=7.5, color="#666", zorder=3)
    out = {}
    side, names = pins
    step = (h - 0.55) / (len(names) + 0.5)
    for i, p in enumerate(names):
        py = y + h - 0.55 - i * step
        if side == "right":
            out[p] = (x + w, py); ax.text(x + w - 0.06, py, p, ha="right", va="center", fontsize=8, zorder=3)
        else:
            out[p] = (x, py); ax.text(x + 0.06, py, p, ha="left", va="center", fontsize=8, zorder=3)
    return out


def wire(ax, a, b, color, mid=None, lw=1.6):
    if mid is None:
        mid = (a[0] + b[0]) / 2
    ax.plot([a[0], mid, mid, b[0]], [a[1], a[1], b[1], b[1]], color=color, lw=lw, zorder=1, solid_capstyle="round")
    for p in (a, b):
        ax.plot(*p, "o", ms=3.5, color=color, zorder=5)


def legend(ax, x, y):
    for i, (lab, col) in enumerate([("3V3 / 5V power", C["pwr"]), ("GND", C["gnd"]), ("Signal", C["sig"]), ("I2C", C["i2c"])]):
        ax.plot([x, x + 0.5], [y - i * 0.32, y - i * 0.32], color=col, lw=2.5)
        ax.text(x + 0.6, y - i * 0.32, lab, va="center", fontsize=8.5)


# ---------------------------------------------------------------- upstream wiring
def wiring_upstream():
    fig, ax = plt.subplots(figsize=(15, 9.5))
    ax.set_xlim(0, 15); ax.set_ylim(0, 9.5); ax.axis("off")
    ax.text(7.5, 9.25, "Upstream node wiring – Maker Feather AIoT S3", ha="center", fontsize=15, fontweight="bold")
    left = ["GPIO4 (A4, ADC1)", "GPIO17", "GPIO5 (A3, ADC1)", "GPIO18", "GPIO6 (A2, ADC1)", "GPIO8", "GND"]
    right = ["3V3", "GPIO42 (SDA)", "GPIO41 (SCL)", "GND ", "GPIO11 VP_EN [on]", "GPIO46 RGB [on]", "GPIO12 buzzer [on]", "GPIO3 button [on]", "GPIO13 VBAT [on]"]
    P = board(ax, 5.6, 2.2, 3.6, 6.4, "Maker Feather AIoT S3", left, right, C["up"])

    wl1 = part(ax, 0.6, 6.6, 2.4, 1.7, "WL1 water-level", ("right", ["S", "+", "–"]), C["up"], "lower strip, 0–4 cm")
    wl2 = part(ax, 0.6, 4.4, 2.4, 1.7, "WL2 water-level", ("right", ["S", "+", "–"]), C["up"], "mounted +3 cm higher")
    rain = part(ax, 0.6, 2.0, 2.4, 1.9, "Raindrop module", ("right", ["AO", "VCC", "GND", "DO (n.c.)"]), C["up"], "LM393 board + rain plate")
    rtc = part(ax, 11.3, 6.2, 2.6, 2.1, "DS3231 RTC", ("left", ["VCC", "SDA", "SCL", "GND"]), C["i2c"], "CR2032 backup")

    wire(ax, wl1["S"], P["GPIO4 (A4, ADC1)"], C["sig"], 4.3)
    wire(ax, wl1["+"], P["GPIO17"], C["pwr"], 4.0)
    wire(ax, wl1["–"], P["GND"], C["gnd"], 3.3)
    wire(ax, wl2["S"], P["GPIO5 (A3, ADC1)"], C["sig"], 4.6)
    wire(ax, wl2["+"], P["GPIO18"], C["pwr"], 4.9)
    wire(ax, wl2["–"], P["GND"], C["gnd"], 3.5)
    wire(ax, rain["AO"], P["GPIO6 (A2, ADC1)"], C["sig"], 5.15)
    wire(ax, rain["VCC"], P["GPIO8"], C["pwr"], 5.35)
    wire(ax, rain["GND"], P["GND"], C["gnd"], 3.7)
    wire(ax, P["3V3"], rtc["VCC"], C["pwr"], 10.3)
    wire(ax, P["GPIO42 (SDA)"], rtc["SDA"], C["i2c"], 10.6)
    wire(ax, P["GPIO41 (SCL)"], rtc["SCL"], C["i2c"], 10.9)
    wire(ax, P["GND "], rtc["GND"], C["gnd"], 11.1)

    ax.text(9.6, 3.2, "[on] = onboard, no wiring needed\nGPIO11 driven HIGH at boot to enable\nthe VP peripheral rail.",
            fontsize=8.5, color="#444", va="top")
    notes = ["Notes",
             "• All analog inputs on ADC1 (GPIO1–10): ADC2 stops working while Wi-Fi is on.",
             "• Sensor VCC comes from a GPIO set HIGH only while sampling (~5 ms) → less electrolysis/corrosion,",
             "  and the analog output can never exceed 3.3 V.",
             "• Power the DS3231 from 3V3 so its on-board I2C pull-ups go to 3.3 V, not 5 V.",
             "• Powered by USB-C power bank or a single 18650 on the board's battery connector."]
    for i, t in enumerate(notes):
        ax.text(0.6, 1.45 - i * 0.26, t, fontsize=8.8, fontweight="bold" if i == 0 else "normal")
    legend(ax, 12.0, 4.6)
    save(fig, "wiring_upstream")


# ---------------------------------------------------------------- downstream wiring
def wiring_downstream():
    fig, ax = plt.subplots(figsize=(15, 10))
    ax.set_xlim(0, 15); ax.set_ylim(0, 10); ax.axis("off")
    ax.text(7.5, 9.75, "Downstream node wiring – second Maker Feather AIoT S3", ha="center", fontsize=15, fontweight="bold")
    left = ["GPIO10 (A0, ADC1)", "GPIO9 (A1)", "GPIO14 (btn)", "GND", "USB (5V)", "GPIO3 button [on]"]
    right = ["GPIO15 (TX)", "GPIO16 (RX)", "GPIO18 (MI)", "GPIO21", "GPIO17 (SCK, PWM)", "GND ", "GPIO2 status LED [on]"]
    P = board(ax, 5.6, 2.6, 3.4, 6.4, "Maker Feather AIoT S3", left, right, C["down"])

    wl3 = part(ax, 0.5, 7.0, 2.4, 1.7, "WL3 arrival probe", ("right", ["S", "+", "–"]), C["down"], "at picnic-area edge")
    btn2 = part(ax, 0.5, 4.9, 2.4, 1.3, "BTN_MANUAL", ("right", ["1", "2"]), C["down"], "INPUT_PULLUP")

    led = part(ax, 11.2, 6.4, 2.9, 2.5, "Alert LEDs", ("left", ["R (220Ω)", "Y (220Ω)", "G (220Ω)", "cathodes → GND"]), C["down"])
    bz = part(ax, 11.2, 3.75, 2.9, 2.3, "Siren driver", ("left", ["1kΩ → S9013 B", "C → buzzer –", "E → GND", "buzzer + → 5V"]), C["down"], "flyback not needed (active buzzer)")
    sv = part(ax, 11.2, 1.0, 2.9, 2.4, "SG90 flag servo", ("left", ["signal (orange)", "+5V (red)", "GND (brown)"]), C["down"], "own 5 V supply + 470µF cap")

    wire(ax, wl3["S"], P["GPIO10 (A0, ADC1)"], C["sig"], 4.2)
    wire(ax, wl3["+"], P["GPIO9 (A1)"], C["pwr"], 4.5)
    wire(ax, wl3["–"], P["GND"], C["gnd"], 3.3)
    wire(ax, btn2["1"], P["GPIO14 (btn)"], C["sig"], 3.85)
    wire(ax, btn2["2"], P["GND"], C["gnd"], 3.65)

    wire(ax, P["GPIO15 (TX)"], led["R (220Ω)"], C["sig"], 10.0)
    wire(ax, P["GPIO16 (RX)"], led["Y (220Ω)"], C["sig"], 10.25)
    wire(ax, P["GPIO18 (MI)"], led["G (220Ω)"], C["sig"], 10.5)
    wire(ax, P["GND "], led["cathodes → GND"], C["gnd"], 10.75)
    wire(ax, P["GPIO21"], bz["1kΩ → S9013 B"], C["sig"], 9.8)
    wire(ax, P["GND "], bz["E → GND"], C["gnd"], 10.9)
    wire(ax, P["GPIO17 (SCK, PWM)"], sv["signal (orange)"], C["sig"], 9.6)

    # separate servo supply
    ax.add_patch(FancyBboxPatch((6.0, 0.3), 3.6, 1.35, boxstyle="round,pad=0.02", ec=C["pwr"], fc="#FFF5F5", lw=1.5))
    ax.text(7.8, 1.45, "Servo 5 V supply", ha="center", fontsize=9, fontweight="bold", color=C["pwr"])
    ax.text(7.8, 1.05, "2nd power-bank USB output\nor 4×AA holder (≈5–6 V)", ha="center", fontsize=8, va="top")
    wire(ax, (9.6, 1.25), sv["+5V (red)"], C["pwr"], 10.2)
    wire(ax, (9.6, 0.65), sv["GND (brown)"], C["gnd"], 10.4)
    ax.plot([6.0, 5.0, 5.0, P["GND"][0]], [0.65, 0.65, P["GND"][1], P["GND"][1]], color=C["gnd"], lw=1.6, ls="--")
    ax.text(2.6, 0.75, "COMMON GROUND (must)", fontsize=8.5, color=C["gnd"], fontweight="bold")
    vx, vy = P["USB (5V)"]
    bx, by = bz["buzzer + → 5V"]
    ax.plot([vx, 5.3, 5.3, 10.7, 10.7, bx], [vy, vy, 2.35, 2.35, by, by], color=C["pwr"], lw=1.6, zorder=1)
    ax.plot(bx, by, "o", ms=3.5, color=C["pwr"], zorder=5)
    ax.text(7.3, 2.42, "USB pin 5 V → buzzer +", fontsize=8.5, color=C["pwr"], ha="center")
    ax.text(0.5, 4.4, "[on] = onboard, no wiring needed.\nTEST button = user button #3.\nGPIO11 (VP_EN) HIGH powers\nthe status LED.", fontsize=8.5, color="#444", va="top")
    legend(ax, 0.6, 2.0 + 0.0)
    save(fig, "wiring_downstream")


# ---------------------------------------------------------------- alert state machine
def state_machine():
    fig, ax = plt.subplots(figsize=(15, 8))
    ax.set_xlim(0, 15); ax.set_ylim(0, 8); ax.axis("off")
    ax.text(7.5, 7.7, "KepalaAir alert model: hazard state + connectivity + acknowledgement (independent)", ha="center", fontsize=14, fontweight="bold")
    S = {"NORMAL": (0.6, 3.4, "#27AE60", "green steady, flag down\n(only if link healthy + fresh)"),
         "WATCH": (4.2, 5.3, "#F1C40F", "yellow slow blink\nchirp every 30 s"),
         "EVACUATE": (7.8, 3.4, "#C0392B", "red fast flash, siren, flag UP\nlatched in NVS (survives reboot)")}
    for k, (x, y, col, sub) in S.items():
        ax.add_patch(FancyBboxPatch((x, y), 3.0, 1.6, boxstyle="round,pad=0.05,rounding_size=0.3", ec=col, fc=col, alpha=0.18, lw=2.5))
        ax.text(x + 1.5, y + 1.15, k, ha="center", fontsize=13, fontweight="bold", color=col if k != "WATCH" else "#B7950B")
        ax.text(x + 1.5, y + 0.5, sub, ha="center", va="center", fontsize=8.3)
    ax.text(0.6, 7.1, "HAZARD STATE", fontsize=10, fontweight="bold", color="#333")
    g = "#333"
    arrow(ax, (2.6, 5.0), (4.2, 5.9), "rain ≥10 s AND slow rise\nOR level ≥ L_WATCH", g, fs=8, lpos=0.3, loff=(-0.9, 0.2))
    arrow(ax, (7.2, 5.9), (9.0, 5.0), "surge / WL3 / manual button", g, fs=8, lpos=0.5, loff=(0.7, 0.1))
    arrow(ax, (4.2, 5.55), (2.9, 5.0), "", g, rad=0.3)
    ax.text(4.1, 5.0, "back to NORMAL after\n5 quiet min, or ranger clears", fontsize=8, color=g)
    arrow(ax, (3.6, 4.45), (7.8, 4.45), "up/surge · WL3 local high water · manual button", g, fs=8)
    arrow(ax, (7.8, 3.75), (3.6, 3.75), "ranger ALL-CLEAR only (confirm dialog,\nlevel near baseline ≥ 60 s, link online)", "#C0392B", fs=8, loff=(0, -0.85))
    ax.add_patch(FancyBboxPatch((11.4, 3.2), 3.3, 3.9, boxstyle="round,pad=0.05,rounding_size=0.2", ec="#7F8C8D", fc="#ECF0F1", lw=2))
    ax.text(13.05, 6.8, "CONNECTIVITY", ha="center", fontsize=10, fontweight="bold", color="#555")
    for i, t in enumerate(["ONLINE / OFFLINE per node", "heartbeat 2 s", "cloud watchdog 6 s + LWT", "downstream failsafe 8 s", "", "OFFLINE + NORMAL/WATCH →", "  red+yellow alternate, no green", "OFFLINE + EVACUATE →", "  keep EVACUATE"]):
        ax.text(11.6, 6.35 - i * 0.33, t, fontsize=8.3, color="#222")
    ax.add_patch(FancyBboxPatch((11.4, 0.7), 3.3, 2.2, boxstyle="round,pad=0.05,rounding_size=0.2", ec="#2471A3", fc="#EBF5FB", lw=2))
    ax.text(13.05, 2.6, "ACKNOWLEDGEMENT", ha="center", fontsize=10, fontweight="bold", color="#2471A3")
    for i, t in enumerate(["PENDING / ACKNOWLEDGED", "per incident (event_id)", "ACK → status LED on only;", "never silences the siren"]):
        ax.text(11.6, 2.2 - i * 0.33, t, fontsize=8.3, color="#222")
    ax.text(0.6, 2.4, "Rules", fontsize=10, fontweight="bold")
    rules = ["• Only a newer, versioned 'alert' message can change state; a stale retained NORMAL never clears an EVACUATE.",
             "• Every incident has a unique event_id; QoS 1 duplicates are processed once (idempotent).",
             "• On reconnect the downstream node re-syncs the retained alert before it is allowed to show green.",
             "• R_WATCH, R_EVAC, L_WATCH are model-scale starting values; to be fixed from calibration runs, then validated separately."]
    for i, t in enumerate(rules):
        ax.text(0.6, 2.0 - i * 0.38, t, fontsize=8.5, color="#333")
    save(fig, "alert_state_machine")


architecture()
wiring_upstream()
wiring_downstream()
state_machine()
print("ok")
