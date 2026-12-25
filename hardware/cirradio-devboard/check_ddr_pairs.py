"""Measure DDR data, masks, fly-by nets and differential pairs using KiCad 10 Python.

Lengths are planar copper between ball centres. The check compares
corresponding legs with the same layer transitions, excluding package delay.
"""
from pathlib import Path
import sys
import unittest

import pcbnew as pcb

path = Path(sys.argv.pop(1) if len(sys.argv) > 1 else 'cirradio-devboard.kicad_pcb')
PAIRS = [('DDR_CK{}', ('U1', 'U2', 'U3', 'R627'))] + [
    ('DDR_DQS_{}' + str(i), ('U1', 'U2' if i < 2 else 'U3')) for i in range(4)
]


# Provisional geometry target. Package and via delays require timing analysis.
DATA_TOLERANCE_MM = 0.10


class DifferentialRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.board = pcb.LoadBoard(str(path))
        cls.board.BuildConnectivity()

    def measure(self, name, order):
        pads = {f.GetReference(): pad for f in self.board.GetFootprints()
                for pad in f.Pads() if pad.GetNetname() == name}
        self.assertEqual(set(pads), set(order))
        connected = self.board.GetConnectivity().GetConnectedItems(pads['U1'])
        self.assertEqual({p.GetParentFootprint().GetReference() for p in connected
                          if isinstance(p, pcb.PAD)} | {'U1'}, set(order), name)
        # Each segment must form part of a single unbranched path. Include
        # through vias as layer transitions at their centre coordinates.
        edges = {}
        vias = set()
        for track in self.board.GetTracks():
            if track.GetNetname() != name:
                continue
            start, end = tuple(track.GetStart()), tuple(track.GetEnd())
            if isinstance(track, pcb.PCB_VIA):
                vias.add(start)
                continue
            for a, b in [(start, end), (end, start)]:
                edges.setdefault(a, []).append((b, track.GetLayer()))
        pos = tuple(pads['U1'].GetPosition())
        prev = None
        lengths, layers = [], []
        count = 0
        changes = set()
        for ref in order[1:]:
            target = tuple(pads[ref].GetPosition())
            length = 0
            stack = []
            # Each package and terminator is mounted on the front.
            previous_layer = pcb.F_Cu
            while pos != target:
                choices = [(q, layer) for q, layer in edges[pos] if q != prev]
                self.assertEqual(len(choices), 1, (name, pos))
                q, layer = choices[0]
                if previous_layer != layer:
                    changes.add(pos)
                previous_layer = layer
                if not stack or layer != stack[-1]:
                    stack.append(layer)
                length += ((q[0]-pos[0])**2 + (q[1]-pos[1])**2)**0.5 / 1e6
                prev, pos = pos, q
                count += 1
                self.assertLessEqual(count, len(edges))
            if previous_layer != pcb.F_Cu:
                changes.add(pos)
            lengths.append(length)
            layers.append(stack)
        self.assertEqual(count * 2, sum(map(len, edges.values())))
        self.assertEqual(changes, vias, name)
        return lengths, layers, len(vias)

    def test_fly_by_routes(self):
        routes = [
            ('DDR_A0', 'R603'), ('DDR_A11', 'R614'), ('DDR_CKE', 'R621'),
            ('DDR_CAS_B', 'R625'), ('DDR_RAS_B', 'R624'), ('DDR_WE_B', 'R626'),
            ('DDR_A8', 'R611'), ('DDR_ODT', 'R623'), ('DDR_A4', 'R607'),
            ('DDR_A14', 'R617'),
        ]
        if self.board.GetCopperLayerCount() == 12:
            routes.extend([
                ('DDR_A1', 'R604'), ('DDR_A2', 'R605'), ('DDR_A3', 'R606'),
                ('DDR_A5', 'R608'), ('DDR_A6', 'R609'), ('DDR_A7', 'R610'),
                ('DDR_A9', 'R612'), ('DDR_A10', 'R613'), ('DDR_A12', 'R615'),
                ('DDR_A13', 'R616'), ('DDR_BA0', 'R618'), ('DDR_BA1', 'R619'),
                ('DDR_BA2', 'R620'), ('DDR_CS_B', 'R622'),
            ])
        for name, resistor in routes:
            with self.subTest(net=name):
                order = ('U1', 'U2', 'U3', resistor)
                lengths, layers, sites = self.measure(name, order)
                for source, target, length, stack in zip(
                        order, order[1:], lengths, layers):
                    print(f'{name} {source} -> {target} {length:.3f} mm  '
                          + ' -> '.join(self.board.GetLayerName(layer)
                                        for layer in stack))
                print(f'{name} total {sum(lengths):.3f} mm  {sites} via sites')

    def test_reset_route(self):
        order = ('U1', 'U2', 'U3', 'R628')
        lengths, _, sites = self.measure('DDR_DRST_B', order)
        print(f'DDR_DRST_B planar legs {lengths} mm, {sites} via sites')

    def test_data_lanes(self):
        for lane in range(4):
            order = ('U1', 'U2' if lane < 2 else 'U3')
            reference = sum(self.measure(f'DDR_DQS_{pol}{lane}', order)[0][0]
                            for pol in 'PN') / 2
            signals = [f'DDR_DQ{i}' for i in range(8 * lane, 8 * lane + 8)]
            signals.append(f'DDR_DM{lane}')
            pending = []
            for name in signals:
                with self.subTest(net=name):
                    lengths, layers, sites = self.measure(name, order)
                    difference = lengths[0] - reference
                    if abs(difference) > DATA_TOLERANCE_MM:
                        pending.append(name)
                    self.assertLessEqual(abs(difference), DATA_TOLERANCE_MM, name)
                    print(f'{name:9s} {lengths[0]:7.3f} mm  '
                          f'DQS{lane} {difference:+7.3f} mm  {sites} via sites  '
                          + ' -> '.join(self.board.GetLayerName(layer)
                                        for layer in layers[0]))

            print(f'Byte {lane} outside 0.10 mm: {", ".join(pending) or "none"}')

    def test_pairs(self):
        for pattern, order in PAIRS:
            with self.subTest(net=pattern):
                p, pl, pv = self.measure(pattern.format('P'), order)
                n, nl, nv = self.measure(pattern.format('N'), order)
                for i, (positive, negative) in enumerate(zip(p, n)):
                    print(pattern.format('P/N'), order[i], '->', order[i+1],
                          f'{positive:.4f} / {negative:.4f} mm')
                self.assertEqual((pl, pv), (nl, nv))
                for i in range(1, len(order)):
                    self.assertLessEqual(abs(p[i-1] - n[i-1]), 0.1, order[i])
                    self.assertLessEqual(abs(sum(p[:i])-sum(n[:i])), 0.1, order[i])


if __name__ == '__main__':
    unittest.main()
