"""Check the active board against KiCad's hierarchical schematic export."""
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
PCB = ROOT/'cirradio-devboard.kicad_pcb'


class BoardTest(unittest.TestCase):
    def test_import(self):
        board = PCB.read_text()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'board.xml'
            subprocess.run(['kicad-cli','sch','export','netlist','--format','kicadxml',
                            '-o',str(out),str(PCB.with_suffix('.kicad_sch'))],check=True)
            schematic = ET.parse(out)
        refs = {c.get('ref'):c.findtext('footprint') for c in schematic.findall('./components/comp')}
        footprints = re.split(r'^\s*\(footprint "',board,flags=re.M)[1:]
        self.assertEqual(len(footprints),len(refs))
        expected = {(node.get('ref'),node.get('pin')):net.get('name')
                    for net in schematic.findall('./nets/net') for node in net.findall('node')}
        actual = {}
        for fp in footprints:
            ref = re.search(r'\(property "Reference" "([^"]+)"',fp)[1]
            self.assertEqual(refs.pop(ref),fp.split('"')[0],ref)
            for number,body in re.findall(r'(?ms)^\t\t\(pad "([^"]+)".*?\n(.*?)^\t\t\)',fp):
                net = re.search(r'\(net "([^"]+)"',body)
                if (ref,number) in {('U401','8'),('U401','24')}:
                    self.assertIsNone(net)
                    continue
                self.assertIsNotNone(net,(ref,number))
                key = ref,number
                self.assertEqual(actual.setdefault(key,net[1]),net[1],key)
        self.assertFalse(refs)
        self.assertEqual(actual,expected)
        self.assertEqual(len(re.findall(r'^\s*\(\d+ "(?:F|In\d+|B)\.Cu" ',board,re.M)),8)

    def test_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'drc.json'
            subprocess.run(['kicad-cli','pcb','drc','--schematic-parity','--format','json',
                            '-o',str(out),str(PCB)],check=True)
            report = json.loads(out.read_text())
        self.assertEqual(report['schematic_parity'],[])
        self.assertEqual(report['violations'],[])
        # KiCad reports open connections separately during placement.
        print(f"Open items in limited CLI report: {len(report['unconnected_items'])}")

    def test_stackup(self):
        board = PCB.read_text()
        self.assertIn('(stackup', board)
        stack = board.split('(stackup',1)[1].split('(pad_to_mask_clearance',1)[0]
        self.assertEqual(stack.count('(type "copper")'),8)
        self.assertEqual(stack.count('(layer "dielectric '),7)
        thickness = [float(t) for t in re.findall(r'\(thickness ([.\d]+)\)',stack)]
        self.assertEqual(thickness,thickness[::-1])
        self.assertAlmostEqual(sum(thickness),1.6)
        for layer in ['In1.Cu','In6.Cu']:
            self.assertRegex(board,rf'\(zone\s+\(net "GND"\)\s+\(layer "{re.escape(layer)}"\)')
