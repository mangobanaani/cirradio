#!/usr/bin/env python3
"""
Generate `connectors.kicad_sch` — debug + host-interface connectors.

Session 6 scope: the two debug interfaces every bring-up needs.
    * J401  — 2×7 0.05" ARM JTAG header (Xilinx 14-pin layout).
            Consumes TDI / TDO / TMS / TCK / TRST / PROG_B labels
            from the Zynq sheet.
    * J402 — USB micro-B host port.
    * U401 — FT232RL USB-UART bridge between J402 and the Zynq's
            PS_UART0 (MIO48/49 once the MIO unit is placed in a
            later session).

Future sessions add: Ethernet RJ45 + KSZ9031 PHY, GPS U.FL + MAX-M10S,
microSD slot, and the rest of the I/O headers.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tools.kicad_sch import Sheet, _snap


def build() -> Sheet:
    FILE_UUID = "8b8b8b8b-0000-4000-9000-000000000001"
    TOP_UUID  = "022c421c-544f-4d9d-862f-81614efd7efa"
    SHEET_REF = "c0c0c0c0-0003-4000-8000-000000000003"

    sch = Sheet(
        title="Connectors & Debug",
        rev="1.0",
        date="2026-05-21",
        company="cirradio",
        comment1="JTAG header, USB-UART (FT232RL), USB micro-B",
        comment2="Session 6",
        uuid=FILE_UUID, ref_offset=400,
        instance_path=f"/{TOP_UUID}/{SHEET_REF}",
    )

    _jtag_header(sch, x=50.8, y=70)
    _usb_uart(sch, x=170, y=70)

    sch.note("CIRRADIO Dev Board — Connectors & Debug", 30.48, 15.24, 2.5)
    sch.note("Session 6: JTAG header + USB-UART. Ethernet, GPS, "
             "microSD, FMC: future sessions.",
             30.48, 20.32, 1.27)

    return sch


# ---------------------------------------------------------------------
# Blocks
# ---------------------------------------------------------------------

def _jtag_header(sch: Sheet, *, x: float, y: float) -> None:
    """Xilinx 14-pin ARM JTAG header (2×7, 1.27 mm pitch):

        odd            even
         1 VREF (+3V3)  2 NC
         3 TRST         4 GND
         5 TDI          6 GND
         7 TMS          8 GND
         9 TCK         10 GND
        11 RTCK (NC)   12 GND
        13 TDO         14 GND
    """
    j = sch.place(
        "Connector_Generic:Conn_02x07_Odd_Even", x=x, y=y,
        value="JTAG",
        footprint="Connector_PinHeader_1.27mm:PinHeader_2x07_P1.27mm_Vertical",
    )
    # Power and signals on odd pins (left side, pin_angle 0 = labels go
    # left), GND on even pins (right side, labels go right).
    sch.wire_pin_to_label(j, "1",  "+3V3", power_symbol="power:+3V3")
    sch.no_connect(j, "2")
    sch.wire_pin_to_label(j, "3",  "TRST", power_symbol=None)
    sch.wire_pin_to_label(j, "5",  "TDI",  power_symbol=None)
    sch.wire_pin_to_label(j, "7",  "TMS",  power_symbol=None)
    sch.wire_pin_to_label(j, "9",  "TCK",  power_symbol=None)
    sch.no_connect(j, "11")  # RTCK — return clock, unused on Zynq
    sch.wire_pin_to_label(j, "13", "TDO",  power_symbol=None)
    for n in ("4", "6", "8", "10", "12", "14"):
        sch.wire_pin_to_label(j, n, "GND", power_symbol="power:GND")


def _usb_uart(sch: Sheet, *, x: float, y: float) -> None:
    """FT232RL USB↔serial bridge + USB micro-B connector.

    Layout: USB connector on the left, FT232RL in the middle.

    Net naming follows the host (Zynq) viewpoint:
        UART0_TXD  = Zynq output, FT232RL input  (RXD pin)
        UART0_RXD  = Zynq input,  FT232RL output (TXD pin)
    """
    # USB micro-B (J402)
    usb = sch.place(
        "Connector:USB_B_Micro", x=x, y=y,
        value="USB micro-B",
        footprint="Connector_USB:USB_Micro-B_Molex_47346-0001",
    )
    sch.wire_pin_to_label(usb, "1", "+5V_USB", power_symbol=None)
    sch.wire_pin_to_label(usb, "5", "GND",     power_symbol="power:GND")
    # ID pin: float for a peripheral device (no OTG host detection here)
    sch.no_connect(usb, "4")
    # Shield to GND through a 0Ω resistor (allows isolation tuning at
    # bring-up; the standard practice on USB devices).
    rsh = sch.place("Device:R", x=x, y=y + 11.43, value="0R", rot=90,
                    footprint="Resistor_SMD:R_0402_1005Metric")
    sch.wire_pin_to_pin(usb, "SH", rsh, "1")
    sch.wire_pin_to_label(rsh, "2", "GND", power_symbol="power:GND")

    # FT232RL (U401)
    u = sch.place(
        "Interface_USB:FT232RL", x=_snap(x + 50), y=y + 5,
        value="FT232RL",
        # SSOP-28 is the FT232RL stock package. The FT232RQ (QFN-32)
        # SKU has the same die / pinout; swap footprint and value if
        # the board build needs the smaller package.
        footprint="Package_SO:SSOP-28_5.3x10.2mm_P0.65mm",
    )
    # USB D+/D- via 22 Ω series resistors (USB 2.0 termination — FT232RL
    # has internal series Rs but external 22 Ω is the conventional belt-
    # and-braces add-on).
    rdp = sch.place("Device:R", x=_snap(x + 25), y=y - 7.62, value="22R",
                    footprint="Resistor_SMD:R_0402_1005Metric")
    rdm = sch.place("Device:R", x=_snap(x + 25), y=y - 2.54, value="22R",
                    footprint="Resistor_SMD:R_0402_1005Metric")
    # USB.D+ (pin 3) -> R -> FT232RL.USBD+ (pin 15)
    # USB.D- (pin 2) -> R -> FT232RL.USBD- (pin 16)
    sch.wire_pin_to_pin(usb, "3", rdp, "1")
    sch.wire_pin_to_pin(rdp, "2", u,   "15")
    sch.wire_pin_to_pin(usb, "2", rdm, "1")
    sch.wire_pin_to_pin(rdm, "2", u,   "16")

    # Power.
    #   FT232RL VCC (pin 20) <- +5V_USB (bus-powered debug)
    #   3V3OUT (pin 17) -- internal 3.3 V LDO output; tie to VCCIO
    #     (pin 4) to power the I/O buffers from the FT232's own LDO
    #     when the rest of the board's +3V3 isn't required to share
    #     ground with the USB host.
    sch.wire_pin_to_label(u, "20", "+5V_USB", power_symbol=None)
    # 3V3OUT (pin 17) is also a power_out — route it through a wire
    # to pin 4 (VCCIO) and to a 100 nF decoupling cap.
    sch.wire_pin_to_pin(u, "17", u, "4", via=(_snap(x + 25), y + 5 - 25.4))

    # GND on all three GND pins + AGND.
    for n in ("7", "18", "21", "25"):
        sch.wire_pin_to_label(u, n, "GND", power_symbol="power:GND")

    # ~RESET (pin 19) — internal POR is fine, but a 10 k pull-up to
    # 3V3OUT keeps it deasserted reliably even with noisy supplies.
    r_rst = sch.place("Device:R", x=_snap(x + 33), y=y + 5, value="10k",
                      footprint="Resistor_SMD:R_0402_1005Metric", rot=90)
    sch.wire_pin_to_pin(u, "19", r_rst, "1")
    # Pin 17 (3V3OUT) is the power-out from FT232's LDO; both r_rst and
    # the VCCIO are on that net. Use a label so we don't have to
    # squeeze yet another wire through the symbol's left edge.
    sch.wire_pin_to_label(r_rst, "2", "FT_3V3OUT", power_symbol=None)
    # Add the same label at the 3V3OUT pin so the two are joined.
    sch.wire_pin_to_label(u, "17", "FT_3V3OUT", power_symbol=None,
                          length=2.54)

    # TEST (pin 26) -> GND. Per datasheet: leave open or tie low for
    # normal operation; tying low is the safer default.
    sch.wire_pin_to_label(u, "26", "GND", power_symbol="power:GND")

    # Crystal oscillator pins — leave open to use FT232RL's internal
    # 12 MHz RC (datasheet supports this for relaxed-timing uses).
    sch.no_connect(u, "27")
    sch.no_connect(u, "28")

    # Configurable I/O — unused on the cirradio board.
    for n in ("12", "13", "14", "22", "23"):
        sch.no_connect(u, n)

    # Modem-control pins (RTS/CTS/DTR/DCD/DSR/RI) — unused.
    for n in ("2", "3", "6", "9", "10", "11"):
        sch.no_connect(u, n)

    # UART data wires. Naming from the host (Zynq) viewpoint:
    #   FT232RL TXD (pin 1, output)  -> UART0_RXD (Zynq receives)
    #   FT232RL RXD (pin 5, input)   <- UART0_TXD (Zynq transmits)
    sch.wire_pin_to_label(u, "1", "UART0_RXD", power_symbol=None)
    sch.wire_pin_to_label(u, "5", "UART0_TXD", power_symbol=None)
    # Keep FT232RL RXD at idle-high until the Zynq MIO output drives
    # the line: 10 k pull-up to FT_3V3OUT. The resistor sits BELOW
    # the FT232RL, well clear of the right-edge pin column (x=240.03)
    # so routing to it doesn't graze adjacent pins (RTS / CTS / DTR /
    # DCR sit on that column too).
    r_uart = sch.place("Device:R", x=_snap(x + 75), y=y + 25, value="10k",
                       footprint="Resistor_SMD:R_0402_1005Metric")
    # Horizontal-first routing: leave FT232RL's pin column on UART0_TXD's
    # y first, then drop vertically. Equivalent: stop the stub label at
    # the pin and start a new label/wire from r_uart.
    sch.wire_pin_to_label(r_uart, "1", "UART0_TXD", power_symbol=None,
                          direction="up")
    sch.wire_pin_to_label(r_uart, "2", "FT_3V3OUT", power_symbol=None,
                          direction="down")

    # VCCIO (pin 4) — power_in tied to FT_3V3OUT.
    sch.wire_pin_to_label(u, "4", "FT_3V3OUT", power_symbol=None)

    # Decoupling on FT232RL VCC and 3V3OUT.
    _decouple_row(sch, rail="+5V_USB", x=_snap(x + 38), y=y - 12.7,
                  n_bulk=0, n_cer=1, plain_label=True)
    _decouple_row(sch, rail="FT_3V3OUT", x=_snap(x + 48), y=y - 12.7,
                  n_bulk=0, n_cer=1, plain_label=True)


def _decouple_row(sch: Sheet, *, rail: str, x: float, y: float,
                  n_bulk: int, n_cer: int,
                  plain_label: bool = False) -> None:
    """Same contract as gen_power's _decouple_row. `plain_label` routes
    the top pin to a global label (no power symbol) — used here because
    +5V_USB and FT_3V3OUT live only on this sheet and don't have stock
    power-port symbols."""
    items = (
        [("10u",  "Capacitor_SMD:C_0805_2012Metric")] * n_bulk
        + [("100n", "Capacitor_SMD:C_0402_1005Metric")] * n_cer
    )
    cx = x
    for val, fp in items:
        c = sch.place("Device:C", x=cx, y=y, value=val, footprint=fp)
        if plain_label:
            sch.wire_pin_to_label(c, "1", rail, power_symbol=None)
        else:
            sch.wire_pin_to_label(c, "1", rail, power_symbol=f"power:{rail}")
        sch.wire_pin_to_label(c, "2", "GND", power_symbol="power:GND")
        cx += 5.08


if __name__ == "__main__":
    sch = build()
    out = Path(__file__).resolve().parent / "connectors.kicad_sch"
    out.write_text(sch.render())
    print(f"wrote {out} ({len(sch._placements)} symbols, "
          f"{len(sch._wires)} wires, {len(sch._labels)} labels)")
