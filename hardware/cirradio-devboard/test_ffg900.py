import csv
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parent
PART = 'XC7Z045-FFG900'
FP = 'FFG900_31x31mm_P1.0mm'


class PackageTest(unittest.TestCase):
    def test_ball_functions(self):
        with (ROOT / 'reference/xc7z045ffg900.csv').open() as source:
            expected = [(name, ball) for ball, name, bank in csv.reader(source)]
        self.assertEqual(len(expected), 900)
        symbol = (ROOT / 'lib/ffg900.kicad_sym').read_text()
        self.assertIn(f'"Footprint" "cirradio:{FP}"', symbol)
        pins = re.findall(r'\(name "([^"]+)"[^\n]*?\s*\(number "([^"]+)"', symbol)
        self.assertCountEqual(expected, pins)

    def test_land_pattern(self):
        fp = (ROOT / f'lib/cirradio.pretty/{FP}.kicad_mod').read_text()
        rows = 'A B C D E F G H J K L M N P R T U V W Y AA AB AC AD AE AF AG AH AJ AK'.split()
        pads = re.findall(r'\(pad "(\w+)" smd circle \(at (\S+) ([^ )]+)\) \(size 0\.53 0\.53\)', fp)
        self.assertCountEqual([(f'{r}{i+1}', str(i-14.5), str(j-14.5))
                               for j, r in enumerate(rows) for i in range(30)], pads)
        self.assertIn('(solder_mask_margin 0.05)', fp)

    def test_project_loader(self):
        from tools import symbols
        units = symbols.PINS_BY_UNIT[f'ffg900:{PART}']
        self.assertEqual(sum(map(len, units.values())), 900)
        for pins in units.values():
            self.assertEqual(len({(x,y) for x,y,_ in pins.values()}), len(pins))
            for x,y,_ in pins.values():
                for v in (x,y):
                    self.assertAlmostEqual(v/1.27, round(v/1.27))
