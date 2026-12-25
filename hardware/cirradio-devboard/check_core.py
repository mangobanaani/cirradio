"""Run with KiCad 10 Python after zone refill."""
import sys
import unittest
from pathlib import Path

import pcbnew as pcb

path = Path(sys.argv.pop(1) if len(sys.argv) > 1 else 'cirradio-devboard.kicad_pcb')


class CoreRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.board = pcb.LoadBoard(str(path))
        cls.board.BuildConnectivity()
        cls.conn = cls.board.GetConnectivity()
        print('Open connections:', cls.conn.GetUnconnectedCount(False))

    def connected(self, ref, number):
        pad = self.board.FindFootprintByReference(ref).FindPadByNumber(number)
        return {(p.GetParentFootprint().GetReference(), p.GetNumber())
                for p in self.conn.GetConnectedItems(pad) if isinstance(p, pcb.PAD)} | {(ref, number)}

    def test_supply(self):
        expected = {(f.GetReference(), p.GetNumber()) for f in self.board.GetFootprints()
                    for p in f.Pads() if p.GetNetname() == '+1V0'}
        self.assertGreater(len(expected), 40)
        self.assertEqual(expected, self.connected('L205', '2'))

    def test_ground(self):
        refs = ['U1', 'U207'] + [f'C{i}' for i in (*range(804, 815), *range(239, 242))]
        expected = {(r, p.GetNumber()) for r in refs
                    for p in self.board.FindFootprintByReference(r).Pads()
                    if p.GetNetname() == 'GND'}
        self.assertGreater(len(expected), 200)
        self.assertFalse(expected - self.connected('C240', '2'))

    def test_ddr_calibration(self):
        for resistor, chip, ball, source in [
            ('R629', 'U1', 'M21', 'C240'),
            ('R630', 'U1', 'N21', 'L204'),
            ('R601', 'U2', 'L8', 'C240'),
            ('R602', 'U3', 'L8', 'C240'),
        ]:
            with self.subTest(resistor=resistor):
                self.assertEqual(self.connected(resistor, '1'), {(resistor, '1'), (chip, ball)})
                self.assertIn((resistor, '2'), self.connected(source, '2'))

    def test_jtag(self):
        for pin, endpoints in {
            '3': {('R811', '2')},
            '5': {('U1', 'P10'), ('R808', '2')},
            '7': {('U1', 'V10'), ('R809', '2')},
            '9': {('U1', 'Y12'), ('R810', '2')},
            '13': {('U1', 'Y10')},
        }.items():
            with self.subTest(pin=pin):
                self.assertEqual(self.connected('J401', pin), endpoints | {('J401', pin)})

    def test_usb_bridge(self):
        for resistor, connector, bridge in [('R402', '3', '15'), ('R403', '2', '16')]:
            with self.subTest(resistor=resistor):
                self.assertEqual(self.connected(resistor, '1'), {(resistor, '1'), ('J402', connector)})
                self.assertEqual(self.connected(resistor, '2'), {(resistor, '2'), ('U401', bridge)})
        self.assertEqual(self.connected('R404', '1'), {('R404', '1'), ('U401', '19')})
        self.assertIn(('U401', '5'), self.connected('R405', '1'))
        shield = [pad for pad in self.conn.GetConnectedItems(
            self.board.FindFootprintByReference('R401').FindPadByNumber('1'))
            if isinstance(pad, pcb.PAD) and pad.GetParentFootprint().GetReference() == 'J402']
        self.assertEqual([pad.GetNumber() for pad in shield], ['SH'] * 6)
        self.assertIn(('R401', '2'), self.connected('C240', '2'))

    def test_uart_receive(self):
        self.assertEqual(self.connected('U401', '1'), {('U401', '1'), ('U1', 'B22')})

    def test_uart_transmit(self):
        self.assertEqual(self.connected('U401', '5'), {('U401', '5'), ('U1', 'C22'), ('R405', '1')})

    def test_configuration_and_radio_controls(self):
        routes = [
            ('U1', 'A8', 'R816', '1'), ('U1', 'Y9', 'R813', '2'),
            ('U1', 'AA9', 'R815', '2'), ('U4', 'L4', 'R1209', '1'),
            ('U4', 'L6', 'U1', 'A9'), ('U1', 'W9', 'R814', '2'),
            ('U1', 'B19', 'R812', '2'),
        ]
        for ball, pin, resistor in [
            ('G6', 'B7', 'R1205'), ('G5', 'B6', 'R1207'),
            ('K5', 'C7', 'R1201'), ('J5', 'B10', 'R1203'),
            ('J4', 'B9', 'R1204'), ('K6', 'A10', 'R1202'),
            ('H4', 'C6', 'R1206'),
        ]:
            routes.append(('U4', ball, 'U1', pin, resistor, '1'))
        for number, ball in enumerate(('M8', 'M7', 'M10', 'M9', 'A7', 'A8', 'A9', 'A10'), 1210):
            routes.append(('U4', ball, f'R{number}', '1'))
        for route in routes:
            with self.subTest(route=route):
                self.assertEqual(self.connected(*route[:2]), set(zip(route[::2], route[1::2])))

    def test_radio_data(self):
        names = ['DATA_CLK', 'FB_CLK', 'RX_FRAME', 'TX_FRAME']
        names.extend(f'{bus}_D{i}' for bus in ('RX', 'TX') for i in range(6))
        for name in names:
            lengths = {}
            for polarity in 'PN':
                net = f'AD_{name}_{polarity}'
                pads = {(f.GetReference(), pad.GetNumber()) for f in self.board.GetFootprints()
                        for pad in f.Pads() if pad.GetNetname() == net}
                with self.subTest(net=net):
                    self.assertEqual({ref for ref, _ in pads}, {'U1', 'U4'})
                    self.assertEqual(len(pads), 2)
                    self.assertEqual(self.connected(*next(iter(pads))), pads)
                    lengths[polarity] = sum(pcb.ToMM(t.GetLength()) for t in self.board.GetTracks()
                                            if t.GetNetname() == net and not isinstance(t, pcb.PCB_VIA))
            skew = abs(lengths['P'] - lengths['N'])
            print(f'AD_{name} planar length difference {skew:.3f} mm')
            if name == 'DATA_CLK':
                self.assertLessEqual(skew, 0.1)

    def test_boot_straps(self):
        for index, ball in enumerate(('F23', 'C23', 'E23', 'C24', 'D24', 'B24', 'C21'), 801):
            with self.subTest(ball=ball):
                self.assertEqual(self.connected('U1', ball), {('U1', ball), (f'R{index}', '1')})

    def test_power_on_reset_pullup(self):
        self.assertEqual(self.connected('U209', '1'), {('U209', '1'), ('R215', '2'), ('U1', 'D21')})

    def test_processor_clock(self):
        self.assertEqual(self.connected('Y801', '3'), {('Y801', '3'), ('U1', 'A22')})

    def test_radio_reference(self):
        self.assertEqual(self.connected('J1201', '1'),
                         {('J1201', '1'), ('R1208', '1'), ('C1201', '1')})
        self.assertEqual(self.connected('C1201', '2'), {('C1201', '2'), ('U4', 'M12')})
        self.assertIn(('R1208', '2'), self.connected('C240', '2'))

    def test_switch(self):
        self.assertIn(('L205', '1'), self.connected('U207', '2'))

    def test_local_regulator(self):
        for pin, targets in {
            '1': {('U207', '6'), ('U207', '10'), ('C237', '1'),
                  ('C238', '1'), ('R222', '1')},
            '5': {('R222', '2')},
            '8': {('C236', '1')},
            '9': {('R211', '2'), ('R212', '1')},
            '4': {('C236', '2'), ('C237', '2'), ('C238', '2'), ('R212', '2')},
        }.items():
            with self.subTest(pin=pin):
                self.assertFalse(targets - self.connected('U207', pin))

    def test_distribution(self):
        for net, source in [('+5V', 'L201'), ('+12V', 'D201'), ('+1V5', 'L203'),
                            ('+3V3A', 'U203'), ('+3V3', 'U202'), ('GND', 'C240'),
                            ('+1V8', 'L202'), ('+1V35', 'L204'), ('AD_1V3', 'L206'),
                            ('VTT', 'U208'), ('VTTREF', 'U208'), ('DDR_REFIN', 'U208'),
                            ('PS_PLL_1V8', 'U1'), ('+5V_USB', 'J402'), ('FT_3V3OUT', 'U401'),
                            ('PG_1V0', 'U207'), ('PG_1V8', 'U204'), ('PG_1V35', 'U206'),
                            ('PG_VTT', 'U208'), ('POR_CT', 'U209'), ('SW_5V', 'U201'),
                            ('FB_5V', 'U201'), ('BOOT_5V', 'U201'), ('RT_5V', 'U201'),
                            ('RC_5V', 'C204'), ('COMP_5V', 'U201'), ('Net-(D201-A)', 'J201'),
                            ('RX_VCO_1V1', 'U4'), ('TX_VCO_1V1', 'U4'),
                            ('RX_VCO_RC', 'C1202'), ('TX_VCO_RC', 'C1203')]:
            with self.subTest(net=net):
                expected = {(f.GetReference(), pad.GetNumber())
                            for f in self.board.GetFootprints() for pad in f.Pads()
                            if pad.GetNetname() == net}
                self.assertGreaterEqual(len(expected), 4 if net in {"+5V", "+12V", "+1V5", "+3V3A"} else 2)
                pin = next(pin for ref, pin in expected if ref == source)
                self.assertEqual(expected, self.connected(source, pin))

    def test_converters(self):
        for unit, coil, cap, resistor, pullup in [
            (204, 202, 218, 205, 219), (205, 203, 224, 207, 220),
            (206, 204, 230, 209, 221), (210, 206, 252, 216, 218),
        ]:
            for pin, targets in {
                '2': {(f'L{coil}', '1')},
                '3': {(f'L{coil}', '2'), (f'R{resistor}', '1'),
                      *((f'C{i}', '1') for i in range(cap + 3, cap + 6))},
                '4': {(f'U{unit}', '7'), ('C240', '2'), (f'R{resistor+1}', '2'),
                      *((f'C{i}', '2') for i in range(cap, cap + 6))},
                '5': {(f'R{pullup}', '2')},
                '8': {(f'C{cap}', '1')},
                '9': {(f'R{resistor}', '2'), (f'R{resistor+1}', '1')},
            }.items():
                with self.subTest(unit=unit, pin=pin):
                    self.assertFalse(targets - self.connected(f'U{unit}', pin))

    def test_via_process(self):
        data = path.read_text()
        self.assertTrue("(capping yes)" in data)
        self.assertTrue("(filling yes)" in data)


if __name__ == '__main__':
    unittest.main()
