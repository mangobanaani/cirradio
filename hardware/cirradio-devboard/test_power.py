"""Check the actual KiCad hierarchy, including connections across sheet boundaries."""
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


class PowerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'board.xml'
            subprocess.run(['kicad-cli','sch','export','netlist','--format','kicadxml',
                            '-o',str(out),str(ROOT / 'cirradio-devboard.kicad_sch')],check=True)
            tree = ET.parse(out)
        cls.parts = {p.get('ref'):p for p in tree.findall('./components/comp')}
        cls.nets = {(n.get('ref'),n.get('pin')):net.get('name')
                    for net in tree.findall('./nets/net') for n in net.findall('node')}

    def check_pins(self, ref, expected):
        for i,net in expected.items():
            self.assertEqual(self.nets.get((ref,str(i))),net,(ref,i))

    def links(self, prefix, a, b):
        return [p.findtext('value') for ref,p in self.parts.items()
                if ref.startswith(prefix) and
                {self.nets.get((ref,'1')),self.nets.get((ref,'2'))} == {a,b}]

    def test_input(self):
        self.check_pins('U201',{2:'+12V',7:'GND',9:'GND'})
        self.assertIn('unconnected',self.nets['U201','3'])
        sw = self.nets['U201','8']
        self.assertEqual(self.links('C',sw,self.nets['U201','1']),['100n'])
        self.assertEqual(self.links('L',sw,'+5V'),['15uH'])
        self.check_pins('D202',{1:sw,2:'GND'})
        fb = self.nets['U201','5']
        self.assertEqual(self.links('R',fb,'+5V'),['52k3'])
        self.assertEqual(self.links('R',fb,'GND'),['10k'])

    def test_bucks(self):
        for ref,rail,en,target in [('U204','+1V8','PG_1V0',1.8),('U205','+1V5','PG_1V8',1.5),
                                   ('U206','+1V35','PG_1V8',1.35),('U207','+1V0','+5V',1.0)]:
            with self.subTest(ref=ref):
                self.assertIn('RPU0010A',self.parts[ref].findtext('footprint'))
                self.check_pins(ref,{1:en,3:rail,4:'GND',5:'PG_'+rail[1:],6:'+5V',7:'GND',10:'+5V'})
                self.assertEqual(self.links('L',self.nets[ref,'2'],rail),['2u2'])
                self.assertEqual(self.links('C',self.nets[ref,'8'],'GND'),['10n'])
                fb = self.nets[ref,'9']
                top, = self.links('R',fb,rail)
                bottom, = self.links('R',fb,'GND')
                def kohm(v):
                    return float(v.replace('k','.'))
                self.assertAlmostEqual(0.8*(1+ kohm(top)/kohm(bottom)),target,delta=0.005)

    def test_ldos_and_reset(self):
        for ref,rail in [('U202','+3V3'),('U203','+3V3A')]:
            self.check_pins(ref,{1:rail,2:rail,3:rail,4:'GND',5:'PG_1V8',7:'+5V',8:'+5V',9:'GND'})
            ss = self.nets[ref,'6']
            self.assertNotEqual(ss,rail)
            self.assertEqual(self.links('C',ss,'GND'),['10n'])
            self.assertEqual(sum(n == ss for n in self.nets.values()),2)
        for pg in ['PG_1V0','PG_1V8']:
            self.assertEqual(self.links('R',pg,'+5V'),['10k'])
        self.assertEqual(self.parts['U209'].findtext('value'),'TPS3808G33DBV')
        self.check_pins('U209',{1:'PS_POR_B',2:'GND',3:'PG_1V35',5:'+3V3',6:'+3V3'})
        self.assertEqual(self.links('R','PS_POR_B','+3V3'),['10k'])
        self.assertEqual(self.links('R','PG_1V35','+3V3'),['10k'])

    def test_power_footprints(self):
        import re
        from tools import symbols
        root = symbols._STOCK_DIR.parent / "footprints"
        checked = set()
        for ref,part in self.parts.items():
            if part.find("sheetpath").get("names") != "/Power Supply/":
                continue
            with self.subTest(ref=ref):
                library,name = part.findtext("footprint").split(":")
                fp = root / (library+".pretty") / (name+".kicad_mod")
                pads = set(re.findall(r'\(pad "(\w+)"',fp.read_text()))
                pins = {pin.get("num") for pin in part.findall("./units/unit/pins/pin")}
                self.assertTrue(pins)
                self.assertEqual(pins,pads)
                checked.add(ref)
        self.assertTrue({f"U20{i}" for i in range(1,10)} <= checked)
