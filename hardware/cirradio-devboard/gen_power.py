#!/usr/bin/env python3
"""
Generate `power.kicad_sch` — the cirradio dev board's main power supply.

The power sheet includes the 12 V input, 5 V preregulator, sequenced
secondary rails, DDR termination and processor reset.

Wiring is done strictly via `wire_pin_to_pin` / `wire_pin_to_label` —
caller never types pin absolute coordinates. The helper looks them up
from the symbol library so geometry is always consistent with the part.

Run:
    KICAD9_SYMBOL_DIR=/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols \
        python3 gen_power.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tools.kicad_sch import Sheet


def build() -> Sheet:
    # Hierarchical UUIDs:
    #   FILE_UUID    — the kicad_sch file's own (header) uuid
    #   TOP_UUID     — the parent (top-level) sheet's own uuid
    #   SHEET_REF    — the uuid of the (sheet …) form in the top sheet
    #                 that *references* this file
    # KiCad addresses components in a sub-sheet by the hierarchical
    # path /<TOP_UUID>/<SHEET_REF>/, NOT by the file's own uuid.
    FILE_UUID = "3b7101aa-07b0-442f-8d00-16920d272bec"
    TOP_UUID  = "022c421c-544f-4d9d-862f-81614efd7efa"
    SHEET_REF = "c0c0c0c0-0001-4000-8000-000000000001"
    sch = Sheet(
        title="Power Supply",
        rev="1.0",
        date="2026-05-21",
        company="cirradio",
        comment1="12 V DC -> 5 V buck (TPS54360B)",
        comment2="Core, auxiliary, I/O and DDR startup",
        uuid=FILE_UUID, ref_offset=200,
        instance_path=f"/{TOP_UUID}/{SHEET_REF}",
    )

    # ---------------------------------------------------------------------
    # 12 V DC input — barrel jack with reverse-polarity Schottky D1
    # ---------------------------------------------------------------------
    # Barrel jack pins: 1 = tip (positive), 2 = sleeve (ground).
    j1 = sch.place(
        "Connector:Barrel_Jack_Switch", x=40.64, y=40.64,
        value="12V DC",
        footprint="Connector_BarrelJack:BarrelJack_Horizontal",
    )
    sch.no_connect(j1, "3")  # unused switched contact
    # Reverse-polarity Schottky with anode at the jack.
    d1 = sch.place(
        "Device:D", x=58.42, y=38.1,    # pin K (at -3.81 local x) and A (at +3.81)
        value="SS54",
        footprint="Diode_SMD:D_SMC",
        rot=180,                         # K on right, A on left after rot
    )
    # j1.1 (tip) is at local (+7.62, +2.54) → abs (j1.x+7.62, j1.y-2.54).
    sch.wire_pin_to_pin(j1, "1", d1, "2")   # tip -> anode of D1
    sch.wire_pin_to_label(d1, "1", "+12V", power_symbol="power:+12V")  # K -> +12V
    sch.wire_pin_to_label(j1, "2", "GND", power_symbol="power:GND")     # sleeve

    # External-source declaration. PWR_FLAG taps into the wire already
    # on the rail. Only +12V needs one — GND has multiple power_out
    # sources elsewhere (the USB connector's GND pin, the regulators'
    # GND power-in pins on driven nets), so an extra GND PWR_FLAG
    # would conflict with USB.GND (power_out) on the same net.
    sch.power_flag_on_pin(d1, "1", direction="up")

    # ---------------------------------------------------------------------
    # Input bulk + ceramic decoupling on +12V (between D1 and U1.VIN).
    # ---------------------------------------------------------------------
    _decouple_row(sch, rail="+12V", x=78.74, y=40.64, n_bulk=1, n_cer=1)

    # ---------------------------------------------------------------------
    # TPS54360B DDA uses the TPS54360DDA symbol pinout, including pad 9.
    u1 = sch.place("Regulator_Switching:TPS54360DDA", x=127, y=60.96,
                   value="TPS54360B", footprint="Package_SO:TI_SO-PowerPAD-8")
    _nets(sch, u1, {1:"BOOT_5V",2:"+12V",4:"RT_5V",5:"FB_5V",
                    6:"COMP_5V",7:"GND",8:"SW_5V",9:"GND"})
    # Internal current source enables default startup. EN is not 12 V tolerant.
    sch.no_connect(u1, "3")
    _passive(sch,"R","100k",96.52,60.96,"RT_5V","GND")
    _passive(sch,"C","100n",157.48,43.18,"BOOT_5V","SW_5V")
    l1 = sch.place("Device:L",x=173.99,y=48.26,value="15uH",rot=90,
                   footprint="Inductor_SMD:L_Coilcraft_XAL1010-XXX")
    _nets(sch,l1,{1:"SW_5V",2:"+5V"})
    d2 = sch.place("Device:D",x=162.56,y=74.93,value="SS54",
                   footprint="Diode_SMD:D_SMC",rot=270)
    _nets(sch,d2,{1:"SW_5V",2:"GND"})
    _passive(sch,"R","52k3",172.72,74.93,"+5V","FB_5V")
    _passive(sch,"R","10k",185.42,74.93,"FB_5V","GND")
    _passive(sch,"R","10k",106.68,88.9,"COMP_5V","RC_5V")
    _passive(sch,"C","2n2",91.44,88.9,"RC_5V","GND")

    # Output decoupling on +5V — bulk + 2× ceramic
    # ---------------------------------------------------------------------
    _decouple_row(sch, rail="+5V", x=193.04, y=60.96, n_bulk=1, n_cer=2)

    # PWR_FLAG on +5V: the rail is driven downstream of the regulator's
    # SW pin via the inductor L1, so the +5V net itself has no
    # power_out source from KiCad's perspective. Tap PWR_FLAG to L1.2
    # (the +5V side of the inductor).
    sch.power_flag_on_pin(l1, "2", direction="up")

    # ---------------------------------------------------------------------
    # 5 V -> 3 V3 LDO (low-noise digital 3.3 V)
    # ---------------------------------------------------------------------
    _ldo_adp7142(sch, rail_in="+5V", rail_out="+3V3", value="ADP7142ARDZ-3.3",
                 x=259.08, y=60.96)

    # ---------------------------------------------------------------------
    # 5 V -> 3 V3A LDO (low-noise analog 3.3 V — separate from digital +3V3
    # so the AD9361 analog supplies don't see digital switching residue)
    # ---------------------------------------------------------------------
    _ldo_adp7142(sch, rail_in="+5V", rail_out="+3V3A", value="ADP7142ARDZ-3.3",
                 x=345.44, y=60.96)

    # ---------------------------------------------------------------------
    # TPS62913 bucks — 5 V -> {1V8, 1V5, 1V35, 1V0}
    # TI SLVSFP4B Eq. 1: Vout = 0.8 V * (1 + Rtop/Rbottom).
    for rail,enable,top,bottom,x,y in [
        ("+1V8", "PG_1V0","10k","8k", 111.76,130.81),
        ("+1V5", "PG_1V8","7k","8k", 203.2,130.81),
        ("+1V35","PG_1V8","5k5","8k",294.64,130.81),
        ("+1V0", "+5V",   "2k","8k", 111.76,200.66),
    ]:
        _buck_tps62913(sch, rail_out=rail, enable=enable,
                       r_top=top, r_bot=bottom, x=x, y=y)

    _termination_tps51200(sch, x=215.9, y=203.2)
    _supervisor_tps3808(sch, x=48.26, y=245.11)

    # U210 uses a distinct 1.3 V domain. VDD_GPO follows this same supply.
    _buck_tps62913(sch, rail_out="AD_1V3", enable="PG_1V8", r_top="5k",
                   r_bot="8k", x=327.66, y=203.2)
    _pg_pullup(sch, label="PG_AD_1V3", x=377.19, y=213.36, rail="+1V8")

    # Startup enables require pullups available before +3V3 exists.
    _pg_pullup(sch, label="PG_1V8", x=161.29, y=140.97, rail="+5V")
    _pg_pullup(sch, label="PG_1V5", x=252.73, y=140.97)
    _pg_pullup(sch, label="PG_1V35", x=344.17, y=140.97)
    _pg_pullup(sch, label="PG_1V0", x=161.29, y=210.82, rail="+5V")
    _pg_pullup(sch, label="PG_VTT", x=279.4, y=203.2)

    # Sheet annotations
    # ---------------------------------------------------------------------
    sch.note("CIRRADIO Dev Board — Power Supply", 110.49, 15.24, 2.5)
    sch.note("12 V -> 5 V buck (TPS54360B), 3.3 V / 3.3 VA LDOs (ADP7142),"
             "  1.8 / 1.5 / 1.35 / 1.3 / 1.0 V bucks (TPS62913).",
             110.49, 20.32, 1.27)
    sch.note("DDR3L termination: VTT and VTTREF track half of +1V35.",
             110.49, 24.13, 1.27)

    sch.note("Startup order", 49.53, 117.0, 2.2)
    for i, line in enumerate(["5 V enables 1.0 V core", "Core PG enables 1.8 V",
                              "1.8 V PG enables I/O and DDR", "Reset waits for 3.3 V and DDR PG"]):
        sch.note(line, 49.53, 125 + 5*i, 1.27)
    return sch


def _power(rail: str) -> str:
    """Map a rail name to its power-symbol lib_id. KiCad's stock
    `power.kicad_sym` covers the common rails (+12V, +5V, +3V3, +1V8,
    +1V5, +1V35, +1V0, GND, PWR_FLAG); anything else (e.g. +3V3A) lives
    in our local `cirradio_power.kicad_sym`."""
    STOCK = {"+12V", "+5V", "+3V3", "+1V8", "+1V5", "+1V35", "+1V0",
             "GND", "PWR_FLAG"}
    lib = "power" if rail in STOCK else "cirradio_power"
    return f"{lib}:{rail}"


def _ldo_adp7142(sch: Sheet, *, rail_in: str, rail_out: str, value: str,
                 x: float, y: float) -> None:
    """Fixed-output ADP7142 with enable gated by auxiliary power good."""
    u = sch.place(
        # The "-X.X" SKU symbols extend the parent. Use the parent here
        # and override Value to pick the actual SKU.
        "Regulator_Linear:ADP7142ARDZ", x=x, y=y, value=value,
        footprint="Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.29x3mm",
    )
    # Pin map: 1 VOUT (power_out), 3 SENSE/ADJ, 4 GND, 5 EN, 6 SS, 8 VIN
    sch.wire_pin_to_label(u, "8", rail_in,  power_symbol=_power(rail_in))
    sch.wire_pin_to_label(u, "4", "GND",    power_symbol="power:GND")
    sch.wire_pin_to_label(u, "1", rail_out, power_symbol=_power(rail_out),
                          direction="right")
    # Stop at SENSE. Extending this return to the next pin shorts SS.
    sch.wire_pin_to_pin(u, "1", u, "3", via=(x + 12.7, y))
    sch.wire_pin_to_label(u, "5", "PG_1V8")
    ss = "SS_"+rail_out[1:]
    sch.wire_pin_to_label(u, "6", ss)
    _passive(sch,"C","10n",x+27.94,y+6.35,ss,"GND")
    # Local bypass on both sides.
    _decouple_row(sch, rail=rail_in,  x=x - 10.16, y=y + 22.86,
                  n_bulk=1, n_cer=1)
    _decouple_row(sch, rail=rail_out, x=x + 10.16, y=y + 22.86,
                  n_bulk=1, n_cer=1)


def _nets(sch, part, connections):
    for pin, net in connections.items():
        power = _power(net) if net.startswith("+") or net == "GND" else None
        sch.wire_pin_to_label(part, str(pin), net, power_symbol=power)


def _passive(sch, kind, value, x, y, a, b, size="0402_1005Metric"):
    family = {"C":"Capacitor", "R":"Resistor"}[kind]
    part = sch.place("Device:"+kind, x=x, y=y, value=value,
                     footprint=f"{family}_SMD:{kind}_{size}")
    _nets(sch, part, {1:a, 2:b})


def _buck_tps62913(sch: Sheet, *, rail_out: str, enable: str,
                   r_top: str, r_bot: str, x: float, y: float) -> None:
    """Single LC stage, S-CONF at VIN for 2.2 MHz, no spread spectrum."""
    suffix = rail_out.removeprefix("+")
    fb, nr = "FB_"+suffix, "NR_"+suffix
    u = sch.place("Regulator_Switching:TPS62913", x=x, y=y, value="TPS62913",
                  footprint="Package_DFN_QFN:Texas_RPU0010A_VQFN-HR-10_2x2mm_P0.5mm")
    _nets(sch,u,{1:enable,3:rail_out,4:"GND",5:"PG_"+suffix,6:"+5V",
                 7:"GND",8:nr,9:fb,10:"+5V"})
    coil = sch.place("Device:L", x=x+20.32, y=y-10.16, value="2u2", rot=90,
                     footprint="Inductor_SMD:L_Coilcraft_XAL5030-XXX")
    sch.wire_pin_to_pin(u,"2",coil,"1")
    _nets(sch,coil,{2:rail_out})
    sch.power_flag_on_pin(coil,"2",direction="up")
    _passive(sch,"R",r_top,x+31.75,y+6.35,rail_out,fb)
    _passive(sch,"R",r_bot,x+39.37,y+6.35,fb,"GND")
    _passive(sch,"C","10n",x-27.94,y+5.08,nr,"GND")
    for dx in (-22.86,-15.24):
        _passive(sch,"C","10u",x+dx,y+29.21,"+5V","GND","0805_2012Metric")
    for dx in (7.62,15.24,22.86):
        _passive(sch,"C","22u",x+dx,y+29.21,rail_out,"GND","0805_2012Metric")


def _termination_tps51200(sch: Sheet, *, x: float, y: float) -> None:
    """TI SLUS812E Table 4-1. Always enabled, without suspend control."""
    u = sch.place("Regulator_Linear:TPS51200DRC", x=x, y=y, value="TPS51200DRC",
                  footprint="Package_SON:VSON-10-1EP_3x3mm_P0.5mm_EP1.65x2.4mm")
    # The stock symbol stacks PGND (4) and exposed pad (11) on GND (8).
    for pin,rail in [("2","+1V35"), ("7","+3V3"), ("8","GND"), ("10","+3V3")]:
        sch.wire_pin_to_label(u, pin, rail, power_symbol=_power(rail))
    for pin,net in [("1","DDR_REFIN"), ("3","VTT"), ("5","VTT"),
                    ("6","VTTREF"), ("9","PG_VTT")]:
        sch.wire_pin_to_label(u, pin, net)

    # REFIN tracks half of VDDQ. Keep REFOUT separate from the divider.
    for dx,rail,signal_pin,supply_pin in [(-35.56,"+1V35","2","1"),
                                          (-22.86,"GND","1","2")]:
        r = sch.place("Device:R", x=x+dx, y=y+35.56, value="10k",
                      footprint="Resistor_SMD:R_0402_1005Metric")
        sch.wire_pin_to_label(r, signal_pin, "DDR_REFIN")
        sch.wire_pin_to_label(r, supply_pin, rail, power_symbol=_power(rail))
    for dx,net,value,size in [(-10.16,"DDR_REFIN","1n","0402_1005Metric"),
                              (0,"+3V3","4u7","0805_2012Metric"),
                              (10.16,"+1V35","10u","0805_2012Metric"),
                              (15.24,"+1V35","10u","0805_2012Metric")]:
        c = sch.place("Device:C", x=x+dx, y=y+35.56, value=value,
                      footprint="Capacitor_SMD:C_"+size)
        sch.wire_pin_to_label(c, "1", net, power_symbol=_power(net) if net.startswith("+") else None)
        sch.wire_pin_to_label(c, "2", "GND", power_symbol=_power("GND"))
    _decouple_signal_row(sch, label="VTT", x=x+25.4, y=y+35.56, n_bulk=3, n_cer=0)
    _decouple_signal_row(sch, label="VTTREF", x=x+52.07, y=y+35.56, n_bulk=0, n_cer=1)


def _supervisor_tps3808(sch: Sheet, *, x: float, y: float) -> None:
    """Monitor the 3.3 V I/O supply and hold MR low until DDR power good."""
    u = sch.place("Power_Supervisor:TPS3808DBV", x=x, y=y, value="TPS3808G33DBV",
                  footprint="Package_TO_SOT_SMD:SOT-23-6")
    _nets(sch,u,{1:"PS_POR_B",2:"GND",3:"PG_1V35",4:"POR_CT",5:"+3V3",6:"+3V3"})
    _passive(sch,"R","10k",x+34.29,y,"+3V3","PS_POR_B")
    _passive(sch,"C","100n",x-30.48,y,"POR_CT","GND")
    _passive(sch,"C","100n",x+15.24,y+17.78,"+3V3","GND")


def _pg_pullup(sch: Sheet, *, label: str, x: float, y: float, rail="+3V3") -> None:
    _passive(sch,"R","10k",x,y,rail,label)


def _decouple_signal_row(sch: Sheet, *, label: str, x: float, y: float,
                         n_bulk: int, n_cer: int) -> None:
    """Like `_decouple_row` but uses a plain global label instead of a
    power symbol — for rails like VTT/VTTREF that aren't KiCad power
    ports."""
    items = (
        [("10u",  "Capacitor_SMD:C_0805_2012Metric")] * n_bulk
        + [("100n", "Capacitor_SMD:C_0402_1005Metric")] * n_cer
    )
    cx = x
    for val, fp in items:
        c = sch.place("Device:C", x=cx, y=y, value=val, footprint=fp)
        sch.wire_pin_to_label(c, "1", label, power_symbol=None,
                              direction="up")
        sch.wire_pin_to_label(c, "2", "GND", power_symbol=_power("GND"))
        cx += 7.62


def _decouple_row(sch: Sheet, *, rail: str, x: float, y: float,
                  n_bulk: int, n_cer: int) -> None:
    """A row of decoupling caps from `rail` to GND, anchored at (x, y).
    Bulk (22 µF, 1206) first, then ceramic (100 nF, 0402), 7.62 mm pitch."""
    items = (
        [("22u",  "Capacitor_SMD:C_1206_3216Metric")] * n_bulk
        + [("100n", "Capacitor_SMD:C_0402_1005Metric")] * n_cer
    )
    cx = x
    for val, fp in items:
        c = sch.place("Device:C", x=cx, y=y, value=val, footprint=fp)
        # In screen coords: cap pin 1 is above the body (rail side),
        # pin 2 is below (GND side).
        sch.wire_pin_to_label(c, "1", rail, power_symbol=_power(rail))
        sch.wire_pin_to_label(c, "2", "GND", power_symbol="power:GND")
        cx += 7.62


if __name__ == "__main__":
    sch = build()
    out = Path(__file__).resolve().parent / "power.kicad_sch"
    out.write_text(sch.render())
    print(f"wrote {out} ({len(sch._placements)} symbols, "
          f"{len(sch._wires)} wires, {len(sch._labels)} labels)")
