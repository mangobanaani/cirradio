"""Cross-check physical balls on the assembled KiCad hierarchy."""
import csv
from pathlib import Path
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent


class BusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'board.xml'
            subprocess.run(['kicad-cli','sch','export','netlist','--format','kicadxml',
                            '-o',str(out),str(ROOT/'cirradio-devboard.kicad_sch')],check=True)
            tree = ET.parse(out)
        cls.parts = {p.get('ref'):p for p in tree.findall('./components/comp')}
        cls.nets = {(n.get('ref'),n.get('pin')):net.get('name')
                    for net in tree.findall('./nets/net') for n in net.findall('node')}
        with (ROOT/'reference/xc7z045ffg900.csv').open() as source:
            cls.balls = {b:n for b,n,_ in csv.reader(source)}

    def test_soc(self):
        u = self.parts['U1']
        self.assertEqual(u.findtext('footprint'),'cirradio:FFG900_31x31mm_P1.0mm')
        self.assertCountEqual([p.get('num') for p in u.findall('./units/unit/pins/pin')],self.balls.keys())
        for ball,fn in self.balls.items():
            if fn.startswith('PS_DDR_'):
                net = 'VTTREF' if 'VREF' in fn else fn[3:-4]
                self.assertEqual(self.nets['U1',ball],net,fn)
            if fn.startswith('VCCO_DDR'):
                self.assertEqual(self.nets['U1',ball],'+1V35')
            if fn == 'GND':
                self.assertEqual(self.nets['U1',ball],'GND')

    def test_memory(self):
        with (ROOT/'reference/mt41k256m16ha.csv').open() as source:
            pins = {row+c:n for row,*names in csv.reader(source) for c,n in zip('123789',names,strict=True)}
        for chip in range(2):
            ref = f'U{chip+2}'
            self.assertIn('MT41K256M16HA',self.parts[ref].findtext('value'))
            self.assertCountEqual([p.get('num') for p in self.parts[ref].findall('./units/unit/pins/pin')],pins.keys())
            mapping = {'VDD':'+1V35','VDDQ':'+1V35','VSS':'GND','VSSQ':'GND',
                       'VREFDQ':'VTTREF','VREFCA':'VTTREF','CK':'DDR_CKP','CK#':'DDR_CKN',
                       'RESET#':'DDR_DRST_B','ZQ':f'DDR_ZQ{chip}'}
            for lane,side in enumerate('LU',2*chip):
                mapping[side+'DM'] = f'DDR_DM{lane}'
                mapping[side+'DQS'] = f'DDR_DQS_P{lane}'
                mapping[side+'DQS#'] = f'DDR_DQS_N{lane}'
            for i in range(16):
                mapping[f'DQ{i}'] = f'DDR_DQ{16*chip+i}'
            for b,n in pins.items():
                if n == 'NC':
                    self.assertIn('unconnected',self.nets[ref,b])
                else:
                    self.assertEqual(self.nets[ref,b],mapping.get(n,'DDR_'+n.split('/')[0].replace('#','_B')),(ref,b))

    def test_termination(self):
        def resistor(a,b,value):
            matches = [p.findtext('value') for r,p in self.parts.items()
                       if r.startswith('R') and {self.nets.get((r,'1')),self.nets.get((r,'2'))} == {a,b}]
            self.assertEqual(matches,[value],(a,b))
        for sig in ['A'+str(i) for i in range(15)]+['BA0','BA1','BA2','ODT','CKE','CS_B','WE_B','RAS_B','CAS_B']:
            resistor('DDR_'+sig,'VTT','40')
        resistor('DDR_CKP','DDR_CKN','80')
        resistor('DDR_DRST_B','GND','4k7')
        resistor('DDR_VRP','GND','80')
        resistor('DDR_VRN','+1V35','80')
        for i in range(2):
            resistor('DDR_ZQ'+str(i),'GND','240')

    def test_control_and_debug(self):
        for net,pins in {
            'PS_CLK':[('U1','A22'),('Y801','3')],
            'PS_POR_B':[('U1','D21'),('U209','1')],
            'UART0_RXD':[('U1','B22'),('U401','1')],
            'UART0_TXD':[('U1','C22'),('U401','5')],
            'TDI':[('U1','P10'),('J401','5')],
            'TMS':[('U1','V10'),('J401','7')],
            'TCK':[('U1','Y12'),('J401','9')],
            'TDO':[('U1','Y10'),('J401','13')],
            'PS_PLL_1V8':[('U1','N18'),('FB801','2')],
            '+1V8':[('FB801','1')],
            '+3V3':[('U1','U9'),('U1','R9'),('U1','T9')],
        }.items():
            for pin in pins:
                self.assertEqual(self.nets[pin],net,pin)
        self.assertIn('unconnected',self.nets['U1','AA12'])
        for i in range(2,9):
            ball, = [b for b,n in self.balls.items() if n == f'PS_MIO{i}_500']
            self.assertEqual(self.nets['U1',ball],f'MIO{i}')
            pulls = [p.findtext('value') for r,p in self.parts.items()
                     if r.startswith('R') and {self.nets.get((r,'1')),self.nets.get((r,'2'))}
                     == {f'MIO{i}','GND'}]
            self.assertEqual(pulls,['20k'])

    def test_lane_isolation(self):
        for group,count in [('DQ',32),('DM',4),('DQS_P',4),('DQS_N',4)]:
            for i in range(count):
                label = f'DDR_{group}{i}'
                refs = [r for (r,pin),n in self.nets.items() if n == label]
                self.assertCountEqual(refs,['U1','U2' if i < count//2 else 'U3'],label)
