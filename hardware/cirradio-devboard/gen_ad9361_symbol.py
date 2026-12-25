"""Generate an AD9361BBCZ library from Analog Devices Rev G, Table 13."""
import csv
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
FONT = '(effects (font (size 1.27 1.27)))'


def classify(name, direction):
    if name.startswith(('VDD', 'VSS')):
        return 4, 'power_in'
    if name.endswith('_LDO_OUT'):
        return 4, 'power_out'
    kind = {'I':'input', 'O':'output', 'I/O':'bidirectional', 'NC':'no_connect'}[direction]
    if name.startswith(('P0_', 'P1_', 'RX_FRAME', 'TX_FRAME', 'DATA_CLK', 'FB_CLK')):
        return 2, kind
    if name.startswith(('RX', 'TX1', 'TX2', 'TX_', 'XTAL', 'RBIAS', 'AUX', 'NC')):
        return 1, kind
    return 3, kind


def generate():
    groups = {i: [] for i in range(1,5)}
    with (ROOT / 'reference/ad9361.csv').open() as source:
        rows = list(csv.reader(source))
    grid = {r+str(c) for r in 'ABCDEFGHJKLM' for c in range(1,13)}
    if len(rows) != 144 or {b for b,n,d in rows} != grid:
        raise ValueError('Expected one entry per BC-144-7 ball')
    for ball,name,direction in rows:
        unit,kind = classify(name,direction)
        groups[unit].append((name,ball,kind))

    lines = ['(kicad_symbol_lib (version 20231120) (generator "gen_ad9361_symbol")',
             '  (symbol "AD9361BBCZ" (pin_names (offset 1.27)) (in_bom yes) (on_board yes)',
             f'    (property "Reference" "U" (at 0 2.54 0) {FONT})',
             f'    (property "Value" "AD9361BBCZ" (at 0 0 0) {FONT})',
             '    (property "Footprint" "cirradio:BGA-144_12x12_0.8mm" (at 0 -2.54 0) (effects (font (size 1 1)) hide))']
    for unit,pins in groups.items():
        # Keep numbered buses in numeric order and group differential pairs.
        pins.sort(key=lambda p: re.sub(r'\d+', lambda m: m[0].zfill(2), p[0]))
        half = (len(pins)+1)//2
        h = (half+1)*1.27
        lines += [f'    (symbol "AD9361BBCZ_{unit}_1"',
                  f'      (rectangle (start -38.1 {h:.2f}) (end 38.1 {-h:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))']
        for i,(name,ball,kind) in enumerate(pins):
            x,angle = (-43.18,0) if i < half else (43.18,180)
            y = h - (1+i%half)*2.54
            lines += [f'      (pin {kind} line (at {x} {y:.2f} {angle}) (length 5.08)',
                      f'        (name "{name}" {FONT}) (number "{ball}" {FONT}))']
        lines.append('    )')
    return '\n'.join(lines + ['  )', ')', ''])


if __name__ == '__main__':
    (ROOT / 'lib/ad9361.kicad_sym').write_text(generate())
