"""Integration checks against the actual hierarchical KiCad netlist."""
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tools import symbols

ROOT = Path(__file__).resolve().parent


class DDRTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'board.xml'
            subprocess.run(['kicad-cli','sch','export','netlist','--format','kicadxml',
                            '-o',str(out),str(ROOT / 'cirradio-devboard.kicad_sch')],check=True)
            tree = ET.parse(out)
        cls.parts = tree.findall('./components/comp')
        cls.nets = {(n.get('ref'), n.get('pin')): net.get('name')
                    for net in tree.findall('./nets/net') for n in net.findall('node')}

    def test_references(self):
        self.assertEqual(len(self.parts), len({p.get('ref') for p in self.parts}))

    def test_termination(self):
        chip, = [p for p in self.parts if p.findtext('value').startswith('TPS51200')]
        pins = {k:v for (r,k),v in self.nets.items() if r == chip.get('ref')}
        self.assertEqual(pins, {
            '1':'DDR_REFIN','2':'+1V35','3':'VTT','4':'GND','5':'VTT',
            '6':'VTTREF','7':'+3V3','8':'GND','9':'PG_VTT','10':'+3V3','11':'GND'})
        self.assertIn('VSON-10-1EP_3x3mm',chip.findtext('footprint'))
        def count(value, a, b):
            return sum(p.findtext('value') == value and
                       {self.nets.get((p.get('ref'),i)) for i in ('1','2')} == {a,b}
                       for p in self.parts)
        self.assertEqual(count('10k','+1V35','DDR_REFIN'),1)
        self.assertEqual(count('10k','DDR_REFIN','GND'),1)
        self.assertEqual(count('1n','DDR_REFIN','GND'),1)
        self.assertEqual(count('100n','VTTREF','GND'),1)
        self.assertEqual(count('10u','VTT','GND'),3)

    def test_memory(self):
        part = 'Memory_RAM:MT41K256M16HA'
        expected = {r+c for r in 'ABCDEFGHJKLMNPRT' for c in '123789'}
        self.assertEqual(set(symbols.PINS[part]),expected)
        block = symbols.SYMBOL_DEFS[part]
        self.assertNotIn('(extends ',block)
        fp = 'Micron_FBGA-96_9x14mm_Layout9x16_P0.8mm'
        self.assertIn('Package_BGA:'+fp,block)
        path = symbols._STOCK_DIR.parent / 'footprints' / 'Package_BGA.pretty' / (fp+'.kicad_mod')
        pads = re.findall(r'\(pad "(\w+)" smd circle\s+\(at (\S+) ([^ )]+)',path.read_text())
        self.assertCountEqual([(b,float(x),float(y)) for b,x,y in pads],
            [(r+c,(int(c)-5)*8/10,(i*8-60)/10)
             for i,r in enumerate('ABCDEFGHJKLMNPRT') for c in '123789'])

    def test_micron_functions(self):
        import csv
        from tools.kicad_sch import Sheet

        with (ROOT / 'reference/mt41k256m16ha.csv').open() as source:
            expected = {r+c: name for r,*names in csv.reader(source)
                        for c,name in zip('123789',names,strict=True)}
        sheet = Sheet('DDR3L package check', project='probe')
        sheet.place('Memory_RAM:MT41K256M16HA',100,100)
        with tempfile.TemporaryDirectory() as tmp:
            sch = Path(tmp) / 'probe.kicad_sch'
            out = sch.with_suffix('.xml')
            sch.write_text(sheet.render())
            subprocess.run(['kicad-cli','sch','export','netlist','--format','kicadxml',
                            '-o',str(out),str(sch)],check=True)
            pins = ET.parse(out).findall('./libparts/libpart/pins/pin')
        def normalize(name):
            name = re.sub(r'~\{(\w+)\}',r'\1#',name)
            return re.sub(r'_\{(\w+)\}',r'\1',name)
        self.assertEqual(len(pins),96)
        self.assertEqual({p.get('num'):normalize(p.get('name')) for p in pins},expected)
