"""
Symbol pin database and lib_symbols cache loader.

Reads `.kicad_sym` files from the KiCad stock symbol directory and from the
local `lib/cirradio.kicad_sym`, and exposes three dicts the schematic
builder needs:

  PINS[lib_id] -> {pin_number: (dx, dy, angle)}    # relative to symbol origin
  SYMBOL_DEFS[lib_id] -> str                       # exact S-expression block
                                                    # to drop into the
                                                    # (lib_symbols ...) cache
  REF_PREFIX[lib_id] -> "R" | "C" | "U" | "J" | ...

A symbol is loaded lazily on first reference. PROP_OFFSETS / DEFAULT_VALUE
have small per-symbol overrides for cosmetic property positions.
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

# Where to look for KiCad stock symbol libraries.
_STOCK_CANDIDATES = [
    os.environ.get("KICAD9_SYMBOL_DIR", ""),
    os.environ.get("KICAD_SYMBOL_DIR", ""),
    "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols",
    "/usr/share/kicad/symbols",
]
_STOCK_DIR = next((Path(d) for d in _STOCK_CANDIDATES if d and Path(d).exists()), None)

# Local project libs (resolved relative to this file: ../lib/<name>.kicad_sym)
_LIB_DIR = Path(__file__).resolve().parent.parent / "lib"
_LOCAL_LIBS = {
    "ffg900": _LIB_DIR / "ffg900.kicad_sym",
    "ad9361": _LIB_DIR / "ad9361.kicad_sym",
    "cirradio": _LIB_DIR / "cirradio.kicad_sym",
    "cirradio_power": _LIB_DIR / "cirradio_power.kicad_sym",
}


def _lib_path(lib_name: str) -> Path:
    if lib_name in _LOCAL_LIBS:
        return _LOCAL_LIBS[lib_name]
    if _STOCK_DIR is None:
        raise FileNotFoundError(
            "KiCad stock symbol directory not found. Set KICAD9_SYMBOL_DIR."
        )
    return _STOCK_DIR / f"{lib_name}.kicad_sym"


@lru_cache(maxsize=128)
def _load_lib(lib_name: str) -> str:
    return _lib_path(lib_name).read_text()


def _find_symbol_block(lib_text: str, sym_name: str) -> str:
    """Return the full `(symbol "sym_name" …)` S-expression as text. Walks
    parens to find the matching close."""
    # Find the symbol header. KiCad uses tabs for indent.
    pattern = re.compile(rf'(?m)^(?P<indent>[ \t]+)\(symbol\s+"{re.escape(sym_name)}"')
    m = pattern.search(lib_text)
    if not m:
        raise KeyError(f"symbol {sym_name!r} not found in library")
    start = m.start()
    # Walk to matching close.
    depth = 0
    i = start
    n = len(lib_text)
    in_string = False
    while i < n:
        c = lib_text[i]
        if c == '"' and (i == 0 or lib_text[i - 1] != '\\'):
            in_string = not in_string
        elif not in_string:
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
                if depth == 0:
                    return lib_text[start: i + 1]
        i += 1
    raise ValueError(f"unbalanced parens reading symbol {sym_name!r}")


_PIN_RE = re.compile(
    r"\(pin\s+\w+\s+\w+\s*"
    r"\(at\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\)\s*"
    r"\(length\s+\S+\)\s*"
    r"(?:\(hide\s+(?:yes|no)\)\s*)?"
    r"\(name\s+\"([^\"]*)\""
    r".*?"
    r"\(number\s+\"([^\"]*)\"",
    re.DOTALL,
)


def _parse_pins(symbol_block: str) -> dict[str, tuple[float, float, float]]:
    """Return {pin_number: (x, y, angle)} for all pins declared in the symbol.
    KiCad puts pins inside (symbol "Name_unit_subunit" …) nested forms.
    Flattens across all units."""
    out: dict[str, tuple[float, float, float]] = {}
    for m in _PIN_RE.finditer(symbol_block):
        x, y, ang = float(m.group(1)), float(m.group(2)), float(m.group(3))
        # group 4 is pin name (unused for indexing), group 5 is pin number
        out[m.group(5)] = (x, y, ang)
    return out


def _parse_pins_by_unit(symbol_block: str, top_name: str) -> dict[int, dict[str, tuple[float, float, float]]]:
    """Return {unit_num: {pin_number: (x, y, angle)}}.

    KiCad multi-unit symbols define each unit's pins in a sub-symbol
    named "<top>_<unit>_<style>" — `_parse_pins_by_unit` finds those
    nested blocks and groups pins per unit. Style 0 holds graphics-only
    content (no pins); style 1 holds the pins.
    """
    out: dict[int, dict[str, tuple[float, float, float]]] = {}
    sub_re = re.compile(
        rf'\(symbol\s+"{re.escape(top_name)}_(\d+)_\d+"(.*?)(?=\(symbol\s+"{re.escape(top_name)}_|\Z)',
        re.DOTALL,
    )
    for m in sub_re.finditer(symbol_block):
        unit = int(m.group(1))
        body = m.group(2)
        pins = _parse_pins(body)
        if pins:  # skip graphics-only sub-symbols
            out.setdefault(unit, {}).update(pins)
    # Unit zero contains pins common to every placeable unit.
    common = out.pop(0, {})
    if common:
        out = {unit: {**common, **pins} for unit,pins in out.items()} or {1: common}
    if not out:
        # No nested unit sub-symbols — treat the whole block as unit 1.
        out[1] = _parse_pins(symbol_block)
    return out


def _ref_prefix(symbol_block: str, lib_id: str) -> str:
    m = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', symbol_block)
    if not m:
        return "U"
    return m.group(1)


def _rewrite_lib_id(symbol_block: str, lib_id: str) -> str:
    """The cached lib_symbols entry must use the full lib_id ("Device:R", not
    just "R"). Rewrite the outer (symbol "Name" ...) header to use lib_id."""
    sym_name = lib_id.split(":", 1)[1]
    # Replace only the first occurrence (the outer header).
    return symbol_block.replace(f'"{sym_name}"', f'"{lib_id}"', 1)


# Public state — populated lazily.
PINS: dict[str, dict[str, tuple[float, float, float]]] = {}
SYMBOL_DEFS: dict[str, str] = {}
REF_PREFIX: dict[str, str] = {}
DEFAULT_VALUE: dict[str, str] = {}
PROP_OFFSETS: dict[str, dict[str, tuple[float, float]]] = {}


def ensure_loaded(lib_id: str) -> None:
    if dict.__contains__(PINS, lib_id):
        return
    lib_name, sym_name = lib_id.split(":", 1)
    block = _find_symbol_block(_load_lib(lib_name), sym_name)
    # Flatten the property-only package aliases used by this project.
    parent = {"Memory_RAM:MT41K256M16HA": "MT41K256M16LY",
              "Regulator_Switching:TPS62913": "TPS62912"}.get(lib_id)
    if parent and f'(extends "{parent}")' in block:
        base = _find_symbol_block(_load_lib(lib_name), parent)
        header = base[:base.index('(property ')]
        props = block[block.index('(property '):block.rindex(')')]
        props = re.sub(r'\(embedded_fonts (yes|no)\)', '', props)
        graphics = base[base.index(f'(symbol "{parent}_'):]
        block = (header + props.rstrip() + "\n\t\t" + graphics).replace(parent, sym_name)
    dict.__setitem__(PINS, lib_id, _parse_pins(block))
    dict.__setitem__(PINS_BY_UNIT, lib_id, _parse_pins_by_unit(block, sym_name))
    dict.__setitem__(REF_PREFIX, lib_id, _ref_prefix(block, lib_id))
    dict.__setitem__(SYMBOL_DEFS, lib_id, _rewrite_lib_id(block, lib_id))


class _AutoLoadDict(dict):
    """Triggers symbol load on read miss."""
    def __getitem__(self, key):
        if not dict.__contains__(self, key):
            ensure_loaded(key)
        return dict.__getitem__(self, key)

    def __contains__(self, key):
        if dict.__contains__(self, key):
            return True
        try:
            ensure_loaded(key)
            return True
        except (KeyError, FileNotFoundError):
            return False


PINS = _AutoLoadDict()
PINS_BY_UNIT = _AutoLoadDict()
SYMBOL_DEFS = _AutoLoadDict()
REF_PREFIX = _AutoLoadDict()
