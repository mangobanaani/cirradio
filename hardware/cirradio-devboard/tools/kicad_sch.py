"""
Minimal KiCad 9 schematic builder.

Replaces the old gen_*.py free-form coordinate emitters. Enforces three
properties that the previous generators violated:

1. Every placement and wire endpoint is on the 1.27 mm KiCad connection
   grid (KiCad ignores wire/pin coincidence otherwise).
2. Reference designators are unique within a sheet — the builder owns
   the counter so two sub-blocks can't both produce "U10".
3. Wires are drawn from a pin's *resolved* absolute coordinate, not from
   a coordinate the caller guessed. Wires you ask the builder to draw
   are guaranteed to terminate at the pin they name.

Usage:
    sch = Sheet("Power Supply", paper="A3")
    j   = sch.place("Connector:Barrel_Jack", 50, 50, value="12V DC",
                    footprint="Connector_BarrelJack:BarrelJack_Horizontal")
    sch.wire_pin_to_label(j, "1", "+12V")     # tip
    sch.wire_pin_to_label(j, "2", "GND")      # sleeve
    sch.power_flag("+12V", 50, 30)
    Path("power.kicad_sch").write_text(sch.render())

The builder only knows about the pins listed in symbols.PINS. Adding a
new part means adding it to that dict — keep pin offsets on the 1.27 mm
grid and you can never produce an off-grid pin.
"""

from __future__ import annotations

import math
import uuid as _uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from . import symbols

GRID = 1.27  # mm — KiCad 50 mil schematic connection grid


def _uid() -> str:
    return str(_uuid.uuid4())


def _snap(v: float) -> float:
    return round(round(v / GRID) * GRID, 4)


def _fmt(v: float) -> str:
    if v == int(v):
        return str(int(v))
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return s or "0"


def _rotate(dx: float, dy: float, deg: float) -> tuple[float, float]:
    """Rotate (dx, dy) by `deg` degrees counter-clockwise around the origin.
    Used to resolve absolute pin positions when a symbol is placed with a
    non-zero rotation."""
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (dx * c - dy * s, dx * s + dy * c)


@dataclass
class Placement:
    lib_id: str
    refdes: str
    value: str
    x: float
    y: float
    rot: float
    footprint: str
    unit: int = 1
    uuid: str = field(default_factory=_uid)
    pin_uuids: dict[str, str] = field(default_factory=dict)
    dnp: bool = False

    def _unit_pins(self) -> dict[str, tuple[float, float, float]]:
        units = symbols.PINS_BY_UNIT[self.lib_id]
        if self.unit not in units:
            raise KeyError(
                f"{self.lib_id} has no unit {self.unit} "
                f"(known units: {sorted(units)})"
            )
        return units[self.unit]

    def pin_xy(self, pin_number: str) -> tuple[float, float]:
        """Absolute (x, y) of the pin's electrical endpoint, snapped to grid.

        KiCad symbol libraries use +Y-UP coordinates (math convention), but
        schematic placement uses +Y-DOWN (screen). So a pin's local Y must
        be negated when projecting to schematic coordinates. The X axis is
        not flipped."""
        pins = self._unit_pins()
        if pin_number not in pins:
            raise KeyError(
                f"{self.lib_id} unit {self.unit} has no pin {pin_number!r} "
                f"(known: {sorted(pins)[:10]}{'...' if len(pins) > 10 else ''})"
            )
        dx, dy, _ang = pins[pin_number]
        rx, ry = _rotate(dx, dy, self.rot)
        return (_snap(self.x + rx), _snap(self.y - ry))


@dataclass
class Wire:
    x1: float
    y1: float
    x2: float
    y2: float
    uuid: str = field(default_factory=_uid)


@dataclass
class Junction:
    x: float
    y: float
    uuid: str = field(default_factory=_uid)


@dataclass
class Label:
    name: str
    x: float
    y: float
    rot: float
    shape: str       # "input" | "output" | "bidirectional" | "passive"
    kind: str        # "global" | "hier" | "local"
    uuid: str = field(default_factory=_uid)


@dataclass
class NoConnect:
    x: float
    y: float
    uuid: str = field(default_factory=_uid)


class Sheet:
    """Mutable in-memory schematic. `render()` returns the .kicad_sch text."""

    def __init__(self, title: str, *, paper: str = "A3",
                 date: str = "", rev: str = "1.0", company: str = "",
                 comment1: str = "", comment2: str = "",
                 uuid: str | None = None,
                 project: str = "cirradio-devboard",
                 instance_path: str | None = None, ref_offset: int = 0):
        self.title = title
        self.paper = paper
        self.date = date
        self.rev = rev
        self.company = company
        self.comment1 = comment1
        self.comment2 = comment2
        self.uuid = uuid or _uid()
        self.project = project
        # `instance_path` is the hierarchical path KiCad uses to address
        # components inside this sheet. For a standalone schematic it's
        # just `/<file_uuid>`; for a sub-sheet the path threads through
        # every parent: `/<top_uuid>/<sheet_ref_uuid>`. If omitted we
        # default to the standalone form.
        self.instance_path = instance_path or f"/{self.uuid}"
        self._placements: list[Placement] = []
        self._wires: list[Wire] = []
        self._junctions: list[Junction] = []
        self._labels: list[Label] = []
        self._no_connects: list[NoConnect] = []
        self._ref_offset = ref_offset
        self._refdes_counter: dict[str, int] = {}
        self._used_refdes: set[str] = set()
        self._notes: list[tuple[str, float, float, float]] = []  # (text, x, y, size)

    # -- placement ---------------------------------------------------------

    def _next_refdes(self, prefix: str) -> str:
        self._refdes_counter.setdefault(prefix, self._ref_offset)
        while True:
            self._refdes_counter[prefix] += 1
            r = f"{prefix}{self._refdes_counter[prefix]}"
            if r not in self._used_refdes:
                self._used_refdes.add(r)
                return r

    def place(self, lib_id: str, x: float, y: float, *, value: str | None = None,
              footprint: str = "", rot: float = 0, refdes: str | None = None,
              dnp: bool = False, unit: int = 1) -> Placement:
        if lib_id not in symbols.PINS:
            raise KeyError(f"{lib_id!r} not in symbol pin database")
        if refdes is None:
            refdes = self._next_refdes(symbols.REF_PREFIX[lib_id])
        elif refdes in self._used_refdes:
            # Multi-unit instances of the same chip share a refdes. Only
            # block a duplicate refdes if the same UNIT of that refdes
            # was already placed (which would be a true conflict).
            if any(p.refdes == refdes and p.unit == unit for p in self._placements):
                raise ValueError(
                    f"duplicate refdes {refdes!r} unit {unit} on sheet {self.title!r}"
                )
        else:
            self._used_refdes.add(refdes)
        v = value if value is not None else symbols.DEFAULT_VALUE.get(lib_id, lib_id.split(":")[1])
        p = Placement(lib_id=lib_id, refdes=refdes, value=v,
                      x=_snap(x), y=_snap(y), rot=rot, footprint=footprint,
                      unit=unit, dnp=dnp)
        # assign pin uuids — only for pins in THIS unit.
        for pin in symbols.PINS_BY_UNIT[lib_id].get(unit, {}):
            p.pin_uuids[pin] = _uid()
        self._placements.append(p)
        return p

    # -- wires -------------------------------------------------------------

    def wire(self, x1: float, y1: float, x2: float, y2: float) -> Wire:
        w = Wire(_snap(x1), _snap(y1), _snap(x2), _snap(y2))
        if (w.x1, w.y1) == (w.x2, w.y2):
            raise ValueError(f"degenerate wire at ({x1},{y1})")
        self._wires.append(w)
        return w

    def wire_pin_to_xy(self, sym: Placement, pin: str, x: float, y: float) -> Wire:
        px, py = sym.pin_xy(pin)
        # If wire is neither perfectly horizontal nor vertical, route through
        # an L-bend so KiCad only sees axis-aligned wires (recommended style).
        tx, ty = _snap(x), _snap(y)
        if px == tx or py == ty:
            return self.wire(px, py, tx, ty)
        # Default: vertical first, then horizontal.
        self.wire(px, py, px, ty)
        return self.wire(px, ty, tx, ty)

    def wire_pin_to_pin(self, a: Placement, ap: str, b: Placement, bp: str,
                        *, bend: str = "vertical_first",
                        via: tuple[float, float] | None = None) -> None:
        """Route an axis-aligned wire from pin `ap` of `a` to pin `bp` of `b`.

        `bend`: "vertical_first" routes along x of `a` then y of `b`;
                "horizontal_first" routes along y of `a` then x of `b`.
        `via`:  one explicit waypoint. The path becomes a-bend1-via-bend2-b
                where each leg is axis-aligned. Empty (zero-length) legs
                are dropped."""
        ax, ay = a.pin_xy(ap)
        bx, by = b.pin_xy(bp)
        self._wire_chain([(ax, ay)] + ([] if via is None else [(_snap(via[0]),
                                                              _snap(via[1]))])
                         + [(bx, by)], bend=bend)

    def _wire_chain(self, pts: list[tuple[float, float]], *,
                    bend: str = "vertical_first") -> None:
        """Emit axis-aligned wires between consecutive points. For any
        consecutive pair that is not already axis-aligned, insert an
        L-bend corner according to `bend`. Degenerate (zero-length)
        segments are silently skipped."""
        cx, cy = pts[0]
        for nx, ny in pts[1:]:
            if cx == nx and cy == ny:
                continue
            if cx == nx or cy == ny:
                self.wire(cx, cy, nx, ny)
            else:
                if bend == "horizontal_first":
                    self.wire(cx, cy, nx, cy)
                    self.wire(nx, cy, nx, ny)
                else:
                    self.wire(cx, cy, cx, ny)
                    self.wire(cx, ny, nx, ny)
            cx, cy = nx, ny

    def wire_path(self, *pts: tuple[float, float]) -> None:
        """Draw a chain of axis-aligned wire segments through explicit
        waypoints. Each consecutive pair must be axis-aligned (same x or
        same y); the helper enforces this for you."""
        self._wire_chain([(_snap(x), _snap(y)) for x, y in pts])

    def junction(self, x: float, y: float) -> Junction:
        j = Junction(_snap(x), _snap(y))
        self._junctions.append(j)
        return j

    # -- labels / power ----------------------------------------------------

    def global_label(self, name: str, x: float, y: float, *, rot: float = 0,
                     shape: str = "passive") -> Label:
        lbl = Label(name=name, x=_snap(x), y=_snap(y), rot=rot,
                    shape=shape, kind="global")
        self._labels.append(lbl)
        return lbl

    def hier_label(self, name: str, x: float, y: float, *, rot: float = 0,
                   shape: str = "bidirectional") -> Label:
        lbl = Label(name=name, x=_snap(x), y=_snap(y), rot=rot,
                    shape=shape, kind="hier")
        self._labels.append(lbl)
        return lbl

    def wire_pin_to_label(self, sym: Placement, pin: str, label_name: str,
                          *, length: float = 5.08, direction: str | None = None,
                          power_symbol: str | None = None) -> Label | Placement:
        """Draw a short stub from `pin` outward, then place a label or
        power-symbol at the end. `direction` is in *screen* coords:
        "up", "down", "left", "right". If omitted, we infer from the
        pin's own angle in the symbol library (which always points
        toward the body interior; outward is the opposite). This is
        more reliable than a pin-vs-center heuristic on densely packed
        multi-unit symbols where the body center is far from any
        edge."""
        px, py = sym.pin_xy(pin)
        if direction is None:
            # Pin local angle (in lib coords, math convention) points
            # toward the symbol body. Outward = +180°. With symbol
            # rotation applied and then KiCad's Y-flip on placement, the
            # mapping from outward-math-angle to screen direction is:
            #     0   -> right    90  -> up
            #     180 -> left     270 -> down
            _, _, pin_ang = symbols.PINS_BY_UNIT[sym.lib_id][sym.unit][pin]
            outward = (pin_ang + 180 + sym.rot) % 360
            direction = {0: "right", 90: "up",
                         180: "left", 270: "down"}.get(outward, "left")
        dxy = {"right": (1, 0), "left": (-1, 0),
               "down": (0, 1), "up": (0, -1)}[direction]
        ex = _snap(px + dxy[0] * length)
        ey = _snap(py + dxy[1] * length)
        self.wire(px, py, ex, ey)
        if power_symbol:
            # Power-port pin is at the origin pointing into the symbol body.
            # Rotate so the symbol's "into" direction matches our wire tail:
            sym_rot = {"up": 0, "right": 270, "down": 180, "left": 90}[direction]
            # IMPORTANT: do *not* override the power symbol's value. KiCad
            # forms power nets by the symbol's lib_id (e.g. "power:+12V"
            # -> net "+12V"). Setting value=label_name would create a
            # second, undriven net carrying the label_name.
            return self.place(power_symbol, ex, ey, rot=sym_rot)
        # Point the text away from the pin, with its anchor at the wire end.
        label_rot = {"right": 0, "left": 180, "up": 90, "down": 270}[direction]
        return self.global_label(label_name, ex, ey, rot=label_rot,
                                 shape="passive")

    def power_flag_on_pin(self, sym: Placement, pin: str, *,
                          length: float = 5.08,
                          direction: str = "up") -> Placement:
        """Wire a PWR_FLAG to an existing component pin that's already on
        the rail. KiCad / kicad-happy then see the PWR_FLAG's power_out
        in the same net the pin belongs to, satisfying ERC's
        power-pin-not-driven check and the RS-001 rail-source audit.

        This is the canonical way to flag an externally-sourced rail
        (e.g. the +12V net coming in from a barrel jack): pass the
        connector's pin or any other component already wired to the
        rail, and we stub a PWR_FLAG off of it.
        """
        px, py = sym.pin_xy(pin)
        dxy = {"up": (0, -1), "down": (0, 1),
               "left": (-1, 0), "right": (1, 0)}[direction]
        ex = _snap(px + dxy[0] * length)
        ey = _snap(py + dxy[1] * length)
        self.wire(px, py, ex, ey)
        # PWR_FLAG's pin is at the symbol origin; rotate so the body
        # points away from the wire (opposite the wire direction).
        flag_rot = {"up": 0, "right": 270, "down": 180, "left": 90}[direction]
        return self.place("power:PWR_FLAG", ex, ey, rot=flag_rot)

    def no_connect(self, sym: Placement, pin: str) -> NoConnect:
        x, y = sym.pin_xy(pin)
        nc = NoConnect(x, y)
        self._no_connects.append(nc)
        return nc

    def note(self, text: str, x: float, y: float, size: float = 1.27) -> None:
        self._notes.append((text, _snap(x), _snap(y), size))

    # -- render ------------------------------------------------------------

    def render(self) -> str:
        L: list[str] = []
        L.append("(kicad_sch")
        L.append("  (version 20231120)")
        L.append('  (generator "cirradio_sch_builder")')
        L.append('  (generator_version "9.0")')
        L.append(f'  (uuid "{self.uuid}")')
        L.append(f'  (paper "{self.paper}")')
        L.append("  (title_block")
        L.append(f'    (title "{self.title}")')
        if self.date:
            L.append(f'    (date "{self.date}")')
        if self.rev:
            L.append(f'    (rev "{self.rev}")')
        if self.company:
            L.append(f'    (company "{self.company}")')
        if self.comment1:
            L.append(f'    (comment 1 "{self.comment1}")')
        if self.comment2:
            L.append(f'    (comment 2 "{self.comment2}")')
        L.append("  )")

        L.append("  (lib_symbols")
        for lib_id in sorted({p.lib_id for p in self._placements}):
            L.append(symbols.SYMBOL_DEFS[lib_id])
        L.append("  )")

        for w in self._wires:
            L.append(
                f'  (wire (pts (xy {_fmt(w.x1)} {_fmt(w.y1)}) '
                f'(xy {_fmt(w.x2)} {_fmt(w.y2)})) '
                f'(stroke (width 0) (type default)) (uuid "{w.uuid}"))'
            )
        for j in self._junctions:
            L.append(
                f'  (junction (at {_fmt(j.x)} {_fmt(j.y)}) (diameter 0) '
                f'(color 0 0 0 0) (uuid "{j.uuid}"))'
            )
        for nc in self._no_connects:
            L.append(
                f'  (no_connect (at {_fmt(nc.x)} {_fmt(nc.y)}) '
                f'(uuid "{nc.uuid}"))'
            )
        for lbl in self._labels:
            tag = {"global": "global_label", "hier": "hierarchical_label",
                   "local": "label"}[lbl.kind]
            align = "left" if lbl.rot in (0,90) else "right"
            extra = f' (shape {lbl.shape})' if lbl.kind in ("global", "hier") else ""
            L.append(
                f'  ({tag} "{lbl.name}"{extra} '
                f'(at {_fmt(lbl.x)} {_fmt(lbl.y)} {_fmt(lbl.rot)}) '
                f'(effects (font (size 1 1)) (justify {align})) (uuid "{lbl.uuid}"))'
            )
        for text, x, y, size in self._notes:
            L.append(
                f'  (text "{text}" (at {_fmt(x)} {_fmt(y)} 0) '
                f'(effects (font (size {_fmt(size)} {_fmt(size)}))))'
            )

        for p in self._placements:
            L.extend(self._render_placement(p))

        L.append('  (sheet_instances')
        L.append('    (path "/" (page "1"))')
        L.append('  )')
        L.append(")")
        return "\n".join(L) + "\n"

    def _render_placement(self, p: Placement) -> list[str]:
        out: list[str] = []
        dnp = "yes" if p.dnp else "no"
        out.append(
            f'  (symbol (lib_id "{p.lib_id}") (at {_fmt(p.x)} {_fmt(p.y)} {_fmt(p.rot)})'
        )
        out.append(
            f'    (unit {p.unit}) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp {dnp})'
        )
        out.append(f'    (uuid "{p.uuid}")')
        # Keep power references hidden and move component fields off the body.
        power = p.refdes.startswith("#")
        if power:
            ref_off = (0, 0)
            val_off = {0:(0,-4),90:(-6,0),180:(0,4),270:(6,0)}[p.rot % 360]
        elif p.refdes.startswith("U"):
            top = max(y for _,y,_ in symbols.PINS_BY_UNIT[p.lib_id][p.unit].values())
            ref_off, val_off = (-5,-top-5), (-5,-top-3)
        elif p.rot in (90,270) and p.lib_id != "Device:D":
            ref_off, val_off = (0,-3.5), (0,-1.7)
        else:
            ref_off, val_off = (3.3,-1), (3.3,1)
        for key, text, default in [("Reference",p.refdes,ref_off), ("Value",p.value,val_off)]:
            dx,dy = symbols.PROP_OFFSETS.get(p.lib_id, {}).get(key,default)
            hide = " hide" if power and key == "Reference" else ""
            out.append(
                f'    (property "{key}" "{text}" '
                f'(at {_fmt(p.x+dx)} {_fmt(p.y+dy)} 0) '
                f'(effects (font (size 1 1)){hide}))'
            )
        out.append(
            f'    (property "Footprint" "{p.footprint}" '
            f'(at {_fmt(p.x)} {_fmt(p.y)} 0) '
            f'(effects (font (size 1.27 1.27)) hide))'
        )
        out.append(
            f'    (property "Datasheet" "" '
            f'(at {_fmt(p.x)} {_fmt(p.y)} 0) '
            f'(effects (font (size 1.27 1.27)) hide))'
        )
        for pin_num in symbols.PINS_BY_UNIT[p.lib_id].get(p.unit, {}):
            out.append(f'    (pin "{pin_num}" (uuid "{p.pin_uuids[pin_num]}"))')
        out.append(
            f'    (instances (project "{self.project}" '
            f'(path "{self.instance_path}" '
            f'(reference "{p.refdes}") (unit {p.unit}))))'
        )
        out.append("  )")
        return out


def _direction_of(ux: float, uy: float) -> str:
    if abs(ux) > abs(uy):
        return "right" if ux > 0 else "left"
    return "up" if uy > 0 else "down"
