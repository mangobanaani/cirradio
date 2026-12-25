#!/usr/bin/env python3
"""Generate the board hierarchy, using stable sub-sheet identifiers."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tools.kicad_sch import _fmt, _snap, _uid

# Stable per-sub-sheet UUIDs so the top sheet keeps the same hierarchy
# across regenerations. (gen_power.py uses these same UUIDs.)
SUB_SHEETS = [
    {
        "name": "Power Supply",
        "file": "power.kicad_sch",
        # UUID of the *(sheet …) reference* in the top sheet — must
        # match the `SHEET_REF` constant in gen_power.py. The sub-sheet
        # file itself has its own (different) UUID inside power.kicad_sch.
        "uuid": "c0c0c0c0-0001-4000-8000-000000000001",
        "x": 40, "y": 60, "w": 60, "h": 30,
        "labels": [],  # power rails are global, no hier labels needed yet
    },
    {
        "name": "Zynq-7045",
        "file": "zynq.kicad_sch",
        # UUID of the (sheet …) reference; must match SHEET_REF in
        # gen_zynq.py.
        "uuid": "c0c0c0c0-0002-4000-8000-000000000002",
        "x": 130, "y": 60, "w": 60, "h": 30,
        "labels": [],
    },
    {
        "name": "Connectors & Debug",
        "file": "connectors.kicad_sch",
        # UUID of the (sheet …) reference; must match SHEET_REF in
        # gen_connectors.py.
        "uuid": "c0c0c0c0-0003-4000-8000-000000000003",
        "x": 220, "y": 60, "w": 60, "h": 30,
        "labels": [],
    },
    {
        "name": "DDR3L Memory", "file": "ddr3l.kicad_sch",
        "uuid": "c0c0c0c0-0004-4000-8000-000000000004",
        "x": 310, "y": 60, "w": 60, "h": 30, "labels": [],
    },
    {
        "name": "AD9361 Interface", "file": "ad9361.kicad_sch",
        "uuid": "c0c0c0c0-0005-4000-8000-000000000005",
        "x": 130, "y": 145, "w": 60, "h": 30, "labels": [],
    },
]

TOP_UUID = "022c421c-544f-4d9d-862f-81614efd7efa"


def render() -> str:
    L: list[str] = []
    L.append("(kicad_sch")
    L.append("  (version 20231120)")
    L.append('  (generator "cirradio_top_builder")')
    L.append('  (generator_version "9.0")')
    L.append(f'  (uuid "{TOP_UUID}")')
    L.append('  (paper "A3")')
    L.append("  (title_block")
    L.append('    (title "CIRRADIO Dev Board")')
    L.append('    (date "2026-05-21")')
    L.append('    (rev "1.0")')
    L.append('    (company "cirradio")')
    L.append('    (comment 1 "Tactical SDR Development Board")')
    L.append('    (comment 2 "Zynq-7045 + AD9361 (work in progress)")')
    L.append("  )")
    L.append("  (lib_symbols)")

    for page,s in enumerate(SUB_SHEETS,2):
        x, y, w, h = s["x"], s["y"], s["w"], s["h"]
        L.append(f'  (sheet (at {_fmt(x)} {_fmt(y)}) (size {_fmt(w)} {_fmt(h)})')
        L.append('    (stroke (width 0.1) (type solid))')
        L.append('    (fill (color 0 0 0 0))')
        L.append(f'    (uuid "{s["uuid"]}")')
        L.append(f'    (property "Sheetname" "{s["name"]}" '
                 f'(at {_fmt(x)} {_fmt(y - 1)} 0) '
                 f'(effects (font (size 1.27 1.27)) (justify left bottom)))')
        L.append(f'    (property "Sheetfile" "{s["file"]}" '
                 f'(at {_fmt(x)} {_fmt(y + h + 1)} 0) '
                 f'(effects (font (size 1.27 1.27)) (justify left top)))')
        for lab in s["labels"]:
            L.append(
                f'    (pin "{lab["name"]}" {lab["shape"]} '
                f'(at {_fmt(lab["x"])} {_fmt(lab["y"])} 0) '
                f'(effects (font (size 1.27 1.27))) (uuid "{_uid()}"))'
            )
        L.append(f'    (instances (project "cirradio-devboard" '
                 f'(path "/{TOP_UUID}" (page "{page}"))))')
        L.append("  )")

    L.append('  (text "CIRRADIO Tactical SDR" (at 130 20 0) '
             '(effects (font (size 3 3))))')
    L.append('  (text "Design review only. RF matching and board layout pending."'
             ' (at 205 120 0) (effects (font (size 1.27 1.27))))')

    L.append('  (sheet_instances')
    L.append('    (path "/" (page "1"))')
    L.append('  )')
    L.append(")")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "cirradio-devboard.kicad_sch"
    out.write_text(render())
    print(f"wrote {out}")
