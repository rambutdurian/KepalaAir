"""Build the printable wiring guide as HTML; print it to PDF from a browser.
usage: python docs/src/wiring_guide.py out.html"""
import base64,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
b=lambda n:'data:image/svg+xml;base64,'+base64.b64encode((ROOT/'img'/f'{n}.svg').read_bytes()).decode()
def T(title,rows):
    return f'<h2>{title}</h2><table><tr><th>✓</th><th>From</th><th>To</th></tr>'+''.join(f'<tr><td class=c></td><td>{a}</td><td>{c}</td></tr>' for a,c in rows)+'</table>'
up=[('Board GND (hole A4)','left blue rail'),('Board 3V3 (hole A2)','left red rail'),('Left blue rail','right blue rail'),('Left red rail','right red rail'),
('WL1 S','A4 (hole A9)'),('WL1 +','SCK (hole A11)'),('WL1 –','blue rail'),('WL2 S','A3 (hole A8)'),('WL2 +','MI (hole A13)'),('WL2 –','blue rail'),
('Rain AO','A2 (hole A7)'),('Rain VCC','MO (hole A12)'),('Rain GND','blue rail'),('RTC SCL','SCL (hole J15)'),('RTC SDA','SDA (hole J16)'),('RTC VCC','right red rail (3V3)'),('RTC GND','blue rail')]
dn=[('Board GND (hole A4)','left blue rail'),('Left blue rail','right blue rail (must have)'),('Board USB (hole J7)','right red rail'),
('TX (hole A15)','A22, red LED long leg in row 22'),('RX (hole A14)','A24, yellow LED long leg in row 24'),('MI (hole A13)','A26, green LED long leg in row 26'),('Three 220 Ω','A23, A25, A27 to left blue rail'),
('14 (hole J8)','J28, MANUAL button'),('A30','left blue rail'),
('21 (hole J9)','J26, then 1k from I26 to I23'),('S9013 legs E, B, C','G22, G23, G24, flat face left'),('J22 (E)','right blue rail'),('Buzzer +','right red rail (USB 5V)'),('Buzzer –','J24 (C)'),
('WL3 S','A0 (hole A5)'),('WL3 +','A1 (hole A6)'),('WL3 –','left blue rail'),
('Servo orange','SCK (hole A11)'),('Servo red / brown','left red rail / left blue rail'),('470 µF + / stripe','left red rail / left blue rail'),('Second 5V supply + / –','left red rail / left blue rail (connect LAST)')]
pathlib.Path(sys.argv[1]).write_text(f'''<meta charset=utf-8><style>@page{{size:A4 landscape;margin:8mm}}body{{font-family:Inter;margin:0;font-size:9.6pt}}
.p{{break-after:page;height:190mm;display:flex;justify-content:center}}.p img{{max-width:100%;max-height:190mm}}
.g{{display:grid;grid-template-columns:1fr 1.25fr;gap:9mm}}h1{{font-size:16pt;margin:0 0 1mm}}h2{{font-size:12pt;margin:2mm 0}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #bbb;padding:1mm 2mm;text-align:left}}.c{{width:4mm}}p{{margin:0}}</style>
<div class=p><img src="{b('breadboard_upstream')}"></div><div class=p><img src="{b('breadboard_downstream')}"></div>
<h1>Wiring checklist</h1><p>Unplug USB first. Work top to bottom and tick each wire. Holes are column + row: hole A9 = column A, row 9. Names like A4, SCK or 21 are the printed names on the board.</p>
<div class=g><div>{T('Upstream (first Maker Feather AIoT S3)',up)}</div><div>{T('Downstream (second Maker Feather AIoT S3)',dn)}</div></div>''')
