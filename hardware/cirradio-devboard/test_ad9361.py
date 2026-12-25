import csv
from pathlib import Path
import re
import unittest

from tools import symbols

ROOT = Path(__file__).resolve().parent
ID = 'ad9361:AD9361BBCZ'
FP = 'BGA-144_12x12_0.8mm'


class PackageTest(unittest.TestCase):
    def test_grid(self):
        pattern = (ROOT / f'lib/cirradio.pretty/{FP}.kicad_mod').read_text()
        pads = re.findall(r'\(pad "(\w+)" smd circle \(at (\S+) ([^ )]+)', pattern)
        expected = [(f'{r}{i+1}', (8*i-44)/10, (8*j-44)/10)
                    for j,r in enumerate('ABCDEFGHJKLM') for i in range(12)]
        self.assertCountEqual(expected, [(b,float(x),float(y)) for b,x,y in pads])

    def test_functions(self):
        with (ROOT / 'reference/ad9361.csv').open() as source:
            expected = [(ball,name) for ball,name,direction in csv.reader(source)]
        symbol = symbols.SYMBOL_DEFS[ID]
        self.assertIn(f'"Footprint" "cirradio:{FP}"', symbol)
        pins = re.findall(r'\(pin (\w+) line [^\n]+\s+\(name "([^"]+)" .*?\(number "(\w+)"', symbol)
        self.assertCountEqual(expected, [(b,n) for t,n,b in pins])
        self.assertEqual({'A3','M3'}, {b for t,n,b in pins if t == 'no_connect'})
        for name,count in [('VSSA',28), ('VSSD',8)]:
            self.assertEqual(count, sum(t == 'power_in' and n == name for t,n,b in pins))

    def test_units(self):
        units = symbols.PINS_BY_UNIT[ID]
        self.assertEqual(len(symbols.PINS[ID]), 144)
        for pins in units.values():
            self.assertEqual(len({(x,y) for x,y,_ in pins.values()}), len(pins))
            for x,y,_ in pins.values():
                for v in (x,y):
                    self.assertAlmostEqual(v/1.27, round(v/1.27))
