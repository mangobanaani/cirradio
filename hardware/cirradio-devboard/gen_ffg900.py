"""Generate the U1 replacement library from the Xilinx FFG900 package table."""
from collections import defaultdict
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PART = 'XC7Z045-FFG900'
FP = 'FFG900_31x31mm_P1.0mm'
ROWS = 'ABCDEFGHJKLMNPRTUVWY'
STROKE = '(stroke (width 0.254) (type default))'
FONT = '(effects (font (size 1.27 1.27)))'


def electrical(name):
    if name == 'RSVDGND':
        return 'no_connect'
    if name.startswith('MGTAVTTRCAL'):
        return 'passive'
    if name.startswith(('VCC', 'GND', 'RSVD', 'MGTAVCC', 'MGTAVTT', 'MGTVCC')):
        return 'power_in'
    if name.startswith('PS_MIO_VREF'):
        return 'input'
    if name.startswith(('IO_', 'PS_MIO', 'PS_DDR_DQ', 'INIT_B', 'DONE')):
        return 'bidirectional'
    if name.startswith(('PS_DDR_VR', 'DX', 'MGTRREF')):
        return 'passive'
    if name.startswith(('PS_DDR_', 'MGTXTX', 'TDO')):
        return 'output'
    if name.startswith(('MGTXRX', 'MGTREFCLK', 'PS_CLK', 'PS_POR', 'PS_SRST',
                        'CFGBVS', 'TCK', 'TDI', 'TMS', 'PROGRAM_B', 'VREF', 'VN', 'VP')):
        return 'input'
    raise ValueError(name)


def symbol(balls):
    groups = defaultdict(list)
    for ball, (name, bank) in balls.items():
        group = bank if bank != 'NA' else ('GND' if name == 'GND' else 'Supply')
        groups[group].append((ball, name))
    lines = ['(kicad_symbol_lib (version 20231120) (generator "gen_ffg900")',
             f'  (symbol "{PART}" (pin_names (offset 1.27)) (in_bom yes) (on_board yes)',
             f'    (property "Reference" "U" (at 0 5.08 0) {FONT})',
             f'    (property "Value" "{PART}" (at 0 0 0) {FONT})',
             f'    (property "Footprint" "cirradio:{FP}" (at 0 -5.08 0) (effects (font (size 1 1)) hide))']
    # Keep banks together. Split large power groups into manageable units.
    unit = 0
    for group in sorted(groups):
        pins = groups[group]
        for start in range(0, len(pins), 84):
            unit += 1
            chunk = pins[start:start+84]
            half = (len(chunk)+1)//2
            height = (half+1)*1.27
            lines += [f'    (symbol "{PART}_{unit}_1"',
                      f'      (rectangle (start -50.8 {height:.2f}) (end 50.8 {-height:.2f}) {STROKE} (fill (type background)))']
            for i, (ball, name) in enumerate(chunk):
                x, angle = (-55.88, 0) if i < half else (55.88, 180)
                y = height - 2.54*(1+i%half)
                lines += [f'      (pin {electrical(name)} line (at {x} {y:.2f} {angle}) (length 5.08)',
                          f'        (name "{name}" {FONT}) (number "{ball}" {FONT}))']
            lines.append('    )')
    return '\n'.join(lines + ['  )', ')', ''])


def footprint(grid):
    lines = [f'(footprint "{FP}" (version 20240108) (generator "gen_ffg900")',
             '  (layer "F.Cu") (attr smd) (solder_mask_margin 0.05)',
             '  (fp_circle (center -16 -16) (end -15.75 -16) (stroke (width 0.15) (type solid)) (fill solid) (layer "F.SilkS"))']
    for layer, d, width in [('F.Fab', 15.5, 0.1), ('F.CrtYd', 16.5, 0.05), ('F.SilkS', 15.65, 0.12)]:
        corners = [(-d,-d), (d,-d), (d,d), (-d,d)]
        if layer != 'F.CrtYd':
            corners[:1] = [(-d, 1-d), (1-d, -d)]
        for (x,y), (u,v) in zip(corners, corners[1:]+corners[:1]):
            lines.append(f'  (fp_line (start {x} {y}) (end {u} {v}) (stroke (width {width}) (type solid)) (layer "{layer}"))')
    for ball, (x,y) in grid.items():
        lines.append(f'  (pad "{ball}" smd circle (at {x} {y}) (size 0.53 0.53) (layers "F.Cu" "F.Paste" "F.Mask"))')
    return '\n'.join(lines + [')', ''])


if __name__ == '__main__':
    rows = list(ROWS) + ['A'+r for r in ROWS[:10]]
    grid = {r+str(c+1): (c-14.5, i-14.5) for i,r in enumerate(rows) for c in range(30)}
    with (ROOT / 'reference/xc7z045ffg900.csv').open() as source:
        records = list(csv.reader(source))
    balls = {ball: (name,bank) for ball,name,bank in records}
    if len(records) != 900 or balls.keys() != grid.keys():
        raise ValueError('Expected exactly one definition for every FFG900 ball')
    (ROOT / 'lib/ffg900.kicad_sym').write_text(symbol(balls))
    (ROOT / f'lib/cirradio.pretty/{FP}.kicad_mod').write_text(footprint(grid))
