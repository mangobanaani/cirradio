# Hardware — CIRRADIO Dev Board

Custom 12-layer routing candidate and 8-layer draft for the CIRRADIO tactical SDR. Target system:
Xilinx Zynq-7045 SoC + Analog Devices AD9361 RF transceiver + DDR3L
memory + GPS + Gigabit Ethernet + RF front-end (LNA / PA / T/R switch /
BPF).

**Status: ground-up rebuild in progress.** The previous procedurally
generated KiCad files are available in Git at `882a65a` — they were a sketch (1054 single-pin
nets, refdes collisions, schematic↔PCB drift, component overlaps) and
are not part of the active design.

## 12-layer routing candidate

[Open the 12-layer project](cirradio-devboard/cirradio-devboard-12l.kicad_pro)
or [inspect its DDR routing](cirradio-devboard/review/ddr-fanout-12l.png).
KiCad 10.0.9 reported zero open connections, zero design-rule violations
and zero schematic mismatches after zone refill. The 12-layer project
uses the same circuit and component placement as the eight-layer draft.
Both project files refer to the same hierarchical sheets.

The 1.6 mm stack adds DDR routing on In2 and In4, with ground on In1,
In3, In5 and In10. The former In2–In6 layers move to In6–In10.
Each copper layer is 35 µm. The outer mask layers are 10 µm, the
central dielectric is 0.16 mm and the other dielectrics are 0.10 mm.
The new address and control routes measure 51.353–61.444 mm in total.

**Do not fabricate.** The 12-layer version has 174 six-step microvia
stacks and two seven-step stacks on +1V35. Confirm the build-up and
reliability with the fabricator. The change in dielectric spacing
requires fresh impedance and timing analysis. The radio pair differences
listed below still apply. The test scripts accept the 12-layer board
filename as the first argument. Run the following in `cirradio-devboard`.

```sh
kicad-cli pcb drc --refill-zones --schematic-parity --exit-code-violations cirradio-devboard-12l.kicad_pcb
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 check_core.py cirradio-devboard-12l.kicad_pcb
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 check_ddr_pairs.py cirradio-devboard-12l.kicad_pcb
```

## Eight-layer PCB routing draft

[Open the board](cirradio-devboard/cirradio-devboard.kicad_pcb),
[view the bare board](cirradio-devboard/review/cirradio-front.png),
or [view the open DDR pads](cirradio-devboard/review/ddr-fanout.png). The board
contains 261 footprints from the active schematic, 184 on the front and
77 on the back. The power routing draft connects the DC input, converters,
sequencing pull-ups, logic and radio rails, DDR termination and reference,
USB supplies and ground. The DDR clock, four strobes, 32 data lines and four
masks are routed, along with A0, A4, A8, A11, A14, CKE, ODT, CAS_B, RAS_B, WE_B and DDR_DRST_B.
KiCad counted 42 open connections after refill, down from 211 before
data routing. **Do not fabricate.**

The remaining nets are A1, A2, A3, A5, A6, A7, A9, A10, A12, A13,
BA0, BA1, BA2 and CS_B. All 32 AD9361 differential signals, seven MIO
straps and the power-on reset connection to U1 D21 are routed.
U209 pin 1 connects to R215 and U1. PUDC_B, PROG_B, INIT_B, DONE and PS_SRST_B
reach their resistors. INIT_B required moving the TDO bend near J401.
PS_SRST_B takes a long path around U1 on In5.Cu.

The [HDI rules](cirradio-devboard/cirradio-devboard.kicad_dru) specify
0.10 mm minimum trace width and copper clearance for the selected signal
nets. Other nets retain the 0.20 mm default. Hole clearance remains
0.25 mm. A single 0.10 mm trace needs 0.30 mm between pads, which fits
the 0.35 mm gaps at U2, U3 and U4. The fabricator must confirm the
stackup, finished copper, registration, filled vias and impedance.
[PCBWay HDI examples](https://www.pcbway.com/hdi-pcb.html)

The DDR fanout needs a coordinated revision around U2 and U3. The
clock and A11 run under U2 N7 (A12) and the A8 and A11 routes occupy
the corresponding U3 escape. Reserve address channels before retuning
the data and clock paths.

PS_CLK runs 10.21 mm on F.Cu from Y801 pin 3 to U1 A22. To clear
the clock, A4 now passes around the north side of Y801. Its first leg
grew by 6.993 mm and exceeds CK by 27.44 mm at U2. Include this
change in the DDR timing review.

J402 connects to U401 through the 22 Ω series resistors R402 and R403.
All six shield pads connect to R401. The USB data pins reverse order
between the connector and bridge. D+ crosses D− on In2.Cu between two
through vias. D− stays on F.Cu. The planar trace lengths total 7.73 mm
and 7.88 mm respectively, excluding the resistors and via barrels.
Review the impedance and return path at the crossover. The +5V_USB
feed crosses the pair on B.Cu. R404 connects to the bridge reset pin
and R405 to its UART receive pin. UART0_RXD connects U401 pin 1 to U1
at B22. The 51.16 mm planar route runs mainly on In5.Cu. To clear it,
the +3V3 via at U1 B23 moved 0.285 mm toward C23 and A8 bends around
the new via position on In2.Cu. Review the offset via land and the
return path at the layer changes.

UART0_TXD connects U1 C22 to U401 pin 5 and the R405 pull-up. The
75.18 mm planar route to U401 runs mainly on B.Cu around the left side
of U1. To clear the exit, A4 and A14 moved their via stacks, CAS_B
shifted on B.Cu and U1 A21 now connects to ground through an In1
microvia. That change added 0.742 mm to the first A4 leg before the
PS_CLK reroute. Review the TX return
path and the revised DDR timing.

J401 now connects TDI, TMS, TCK and TDO to U1. TRST connects to its
pull-up at R811. The JTAG routes use seven stacked signal via sites
and 30 U1 ground microvias. A short +1V8 trace on B.Cu connects C817
to the supply via beside TMS. Check the TCK return path at its layer
changes during layout review.

The board defaults require filled and copper-capped vias. The 0.50 mm
vias with 0.30 mm drills sit directly in BGA and passive pads. On U2,
U3 and U4 the via diameter exceeds the nominal 0.45 mm ball land.
Have the fabricator and assembler review the resulting copper, mask,
paste and annular rings before committing to this process. Verify load
budgets, voltage drop, sequencing, regulator stability, thermal paths
and decoupling placement. Connectivity checks do not qualify these.

The board uses 123 ground microvias from F.Cu to In1 and
173 stacked signal via sites from F.Cu through In1 to In2. Each step
uses a 0.30 mm land and 0.10 mm drill. The provisional 0.20 mm In1–In2
dielectric gives a 2:1 depth-to-drill ratio. Confirm the build-up,
filling process and stacked via reliability with the fabricator.
A different stackup or fanout may be necessary.

Three +1V35 connections reach In3 using three microvias each. At U2
the two stacks are aligned. At U3 a 0.327 mm trace on In1 joins the
first microvia to the lower pair. Review the local ground clearance
around this trace, the via spacing and the three-step build-up with
the fabricator before release.

After zone refill run the connectivity checks from `cirradio-devboard`
using KiCad 10's Python on macOS.

```sh
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 check_core.py
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 check_ddr_pairs.py
```

The provisional 160 × 100 mm outline has four 3.2 mm cutouts centred
5 mm from each adjacent edge. The eight-layer stackup assumes 35 µm
copper and symmetric FR-4 spacings of 0.10, 0.20, 0.10, 0.50, 0.10,
0.20 and 0.10 mm, with 10 µm mask on each side. In1 and In6 carry
ground zones. In3 carries the converter outputs. In4 carries 5 V,
3.3 V and the DDR VTTREF zone. In2 also carries local 1.8 V and VTT
copper. Allow for those areas when planning signal paths. The older ten-layer notes are obsolete.
Confirm enclosure fit, mounting clearances, connector access, assembly
tolerances, BGA escape and impedance geometry with the board supplier
before fixing the stackup or routing. The two unused FT232RL pads 8
and 24 have no net as shown in the [FTDI SSOP pinout](https://www.ftdichip.com/Support/Documents/DataSheets/ICs/DS_FT232R_V212.pdf#page=7).

On macOS, generate a separate, unfilled placement draft with KiCad 10's
bundled Python. The generator refuses to replace an existing PCB. It
creates new footprint IDs. Preserve the active PCB during routing and
use KiCad's schematic update for subsequent edits.

```bash
cd hardware/cirradio-devboard
draft=$(mktemp -d)
cp -R lib fp-lib-table "$draft/"
cp cirradio-devboard.kicad_pro "$draft/draft.kicad_pro"
kicad-cli sch export netlist --format kicadxml -o "$draft/board.xml" cirradio-devboard.kicad_sch
/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 gen_board.py "$draft/board.xml" "$draft/draft.kicad_pcb"
python3 -m unittest -v test_board
```

The board tests compare each designator, footprint and numbered pad net
against a fresh XML export. They check the stackup, DRC violations and
schematic parity separately from open connections. For release, run
`kicad-cli pcb drc --refill-zones --schematic-parity --exit-code-violations cirradio-devboard.kicad_pcb`
and resolve all open connections and other findings.

## U1 replacement checkpoint

**Schematic review only.** U1 now uses all 19 units of
`ffg900:XC7Z045-FFG900`. The schematic assumes cascaded JTAG boot with
MIO2–8 strapped low through 20 kΩ resistors. No QSPI device is present.
Both MIO banks use 3.3 V. [AMD UG585](https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM/MIO-EMIO-Signals)
assigns UART0 RX/TX to MIO14/15. Review the matching PS configuration
before enabling UART in firmware.

Bank 33 carries the AD9361 differential interface. Bank 34 carries its
control bus. Other unused pins are marked NC. The schematic assumes
1.8 V on banks 33–35 and 3.3 V on HR banks.
All GTX quads are unused. The GTX supply and calibration ties must be
revisited before any GTX use. The PLL uses the filtered auxiliary feed.

The [Xilinx package table](https://www.xilinx.com/support/packagefiles/z7packages/xc7z045ffg900pkg.txt)
dated 2012-09-18 supplies columns 1, 2 and 4 (ball, function, bank) in
`reference/xc7z045ffg900.csv`. The original download has SHA-256
`41fc3a942109a8714f66fb918a4b8bc499b5217899b59777fc170d4a3137f553`.
[AMD UG865](https://docs.amd.com/api/khub/documents/kOAtMqkVamwUDaIfCXO91A/content)
figures 3-45 and 4-13 and table A-1 specify the grid and package geometry.
The footprint uses 1 mm pitch, 0.53 mm lands and 0.63 mm mask openings.

From `hardware/cirradio-devboard`, run `python3 gen_ffg900.py` and
`python3 -m unittest -v test_ffg900`. These checks cover pin identity,
grid alignment and pad geometry. Electrical types, power connections,
bank voltages and assembly tolerances still require engineering review.

## AD9361 digital bring-up

U4 uses `ad9361:AD9361BBCZ` on sheet 6. The old
`cirradio:AD9361BBCZ` is incomplete. The replacement splits the part
into analog/RF, digital data, control and supply units. Its source is
`reference/ad9361.csv` (ball, mnemonic, direction), transcribed from
[Analog Devices AD9361 Rev. G](https://www.analog.com/media/en/technical-documentation/data-sheets/ad9361.pdf),
Table 13. Supply and ground inputs use KiCad power input types, and
the two VCO regulator outputs use power output types.

The existing BC-144-7 footprint has a 12 by 12 grid on 0.8 mm pitch.
The coordinate test does not qualify pad diameter, mask or paste for
assembly. A3 and M3 are NC. Review all unused signal terminations
against Table 13 during schematic capture.

From `hardware/cirradio-devboard`, run `python3 gen_ad9361_symbol.py`
then `python3 -m unittest -v test_ad9361 test_ffg900`. The AD9361 tests
check the generated symbol against the local transcription, the full
pad grid and the project loader. Run `python3 -m unittest -v test_radio` with
KiCad CLI and tclsh for cross-sheet and XDC checks.

The 40 MHz reference runs on F.Cu from J1201 to C1201 (7.52 mm) and
from C1201 to U4 M12 (14.41 mm). R1208 moved to put its signal pad
directly on the input trace. Its ground via moved with it. Check the
input impedance and coupling along the TX1 pads before release.

The board requires a 40 MHz external reference at J1201. The input has
a 49.9 Ω termination and AC coupling to XTALN. Keep the amplitude at M12
at or below 1.3 V peak-to-peak. XTALP floats. U210 powers AD_1V3 and
VDD_GPO together. VDD_INTERFACE uses 1.8 V. Verify ramp order, local
decoupling, load and supply noise against
[ADI UG-570](https://www.analog.com/media/en/technical-documentation/user-guides/ad9361.pdf#page=120).

The 16 radio pairs are connected. The planar length differences range
from 0.017 mm on DATA_CLK to 12.781 mm on TX_D4. FB_CLK differs by
8.127 mm. The conductors also use different layers and via counts.
Reroute and match the pairs before interface timing and impedance review.
Run `check_core.py` with KiCad Python for the per-pair measurements.

The SPI and control nets connect U4 to U1 and their bias resistors.
R1209 connects to RBIAS. R1210–R1213 now sit beside TX1 and
R1214–R1217 beside TX2. Six U4 ground pads on row L use microvias
to In1 to clear the SPI data output. Review these returns and the
SPI trace lengths with the differential bus layout.

**No RF path is populated.** Keep transmit disabled. RX inputs are
grounded and each TX output has an individual zero-ohm link to AD_1V3
per the unused-port configuration. Replace these ties for the selected
ports when integrating the matching and bias networks.

`radio_pins.py` drives both the KiCad mapping and `fpga/constraints/pinout.xdc`.
The AD9361 P1 receive bus maps to the legacy RTL name `p0_d`. P0 transmit
maps to `p0_tx`. Bank 33 uses LVDS with termination on FPGA receivers
and a clock-capable DATA_CLK pair. Bank 34 uses LVCMOS18. See
[AMD UG471](https://docs.amd.com/api/khub/documents/IbGcnPFe6eF19RHma_Y~IA/content#page=92).

The RTL boundary is `ad9361_board.sv`. The system top still needs to
connect PS SPI0 through EMIO, four GPIO controls, AXI streams, reset
and the clock network. Derive the SERDES clocks from the buffered
DATA_CLK and verify DDR framing, input/output delays and timing in
Vivado. Existing serializer and deserializer behavior is unverified.
The XDC test evaluates Tcl syntax and checks the package map without
running placement or timing analysis.

## DDR3L and termination checkpoint

The target memory is `Memory_RAM:MT41K256M16HA` from KiCad 10.
Its 9 × 14 mm package has 16 rows and six populated columns (1–3,
7–9). The old project symbol and footprint are obsolete. The CSV in
`reference/mt41k256m16ha.csv` lists those columns in order from
[Micron Figure 7](https://www.infinite-electronics.kr/datasheet/1b-MT41K256M16HA-107-IT-E.pdf#page=17).
U2 serves DQ0–15 and U3 serves DQ16–31 on a single 32-bit rank
(1 GiB). The shared address and command nets use 40 Ω termination to VTT.
The 80 Ω calibration resistors sit on the back beneath U1. R629 connects
DDR_VRP at M21 to ground and R630 connects DDR_VRN at N21 to +1V35.
The CKE trace on In2.Cu bends around the VRP via. The two memory ZQ
balls connect to ground through individual 240 Ω resistors on the back.
R601 serves U2 and R602 serves U3. The layout uses a through via at each
ZQ ball. The nearby A4, A8, A11, CAS_B and WE_B traces were adjusted
for clearance. C618 and its vias moved 0.05 mm toward the board top.

The clock pair uses 80 Ω across CK and CK#. See [AMD UG933](https://docs.amd.com/api/khub/documents/emfVNNoDnc5paYCtwGzwPg/content#page=64),
tables 5-7 through 5-11. The clock follows U1 → U2 → U3 → R627.
A0, A4, A8, A11, A14, CKE, ODT, CAS_B, RAS_B and WE_B follow the same device order. The other 14 terminated
address and control nets still need routing.

| Fly-by net | U1 to U2 (mm) | U2 to U3 (mm) | U3 to terminator (mm) | Via sites |
| --- | ---: | ---: | ---: | ---: |
| A0 | 37.619 | 21.797 | 27.637 to R603 | 10 |
| A4 | 53.276 | 23.324 | 11.020 to R607 | 8 |
| A8 | 43.840 | 22.249 | 7.895 to R611 | 8 |
| A11 | 43.807 | 20.109 | 8.088 to R614 | 6 |
| A14 | 54.797 | 19.179 | 7.854 to R617 | 11 |
| CKE | 42.763 | 18.494 | 14.536 to R621 | 2 |
| ODT | 36.771 | 26.006 | 15.281 to R623 | 11 |
| CAS_B | 46.262 | 27.371 | 14.784 to R625 | 4 |
| RAS_B | 28.316 | 25.232 | 15.232 to R624 | 7 |
| WE_B | 46.219 | 30.689 | 14.212 to R626 | 6 |

The reset route follows U1 → U2 → U3 → R628, with planar legs of
30.676, 20.273 and 6.307 mm. R628 moved beside U3. MIO3 and MIO5
were rerouted to clear the reset escape.

The first legs exceed the clock length to U2 by 2.48–28.96 mm. Check
setup and hold at both receivers with package, layer and via delays
included. The fly-by test verifies pad order and connectivity only.

A4 uses three stacked via sites and five through vias. To clear A4,
the A11 via stack at U1 moved 0.30 mm toward the adjacent ball and
the first CKE leg grew by 1.007 mm. Review the offset via land at U1
and the parallel A4 traces near U2.

Rerouting A14 around U1 and moving the DQ28 tuning bends near U2
shortened the first A14 leg by 10.068 mm and added 0.828 mm to CKE.
DQ28 remains at 39.080 mm. A14 still exceeds CK by 28.96 mm at U2,
the largest first-leg difference. Include its six stacked via sites
in the timing review. The complete A14 route uses eight stacked sites
and three through vias.

The revised A4 route bypasses the U3
ground pad at (172.9, 72.8) mm on In2.Cu. That pad now connects to
In1 through a microvia. Review its return path with the A14 transitions.

A8 uses six stacked via sites and two through vias. The first leg runs
beside the revised A11 escape on In2.Cu near U1. Include these changes
in the coupling and propagation delay review.

ODT uses seven stacked via sites and four through vias. Three U1 ground
pads now connect to In1 through microvias, and both C608 vias moved
within their pads. Review the return paths at the ODT layer changes
and the C608 decoupling loop before fabrication.

WE_B uses two stacked via sites near U2 to reach its front-layer pad.
The A11 through via near U2 moved 0.30 mm and DQ23 was retuned on In2.Cu to make room.
At U3, WE_B has travelled 76.908 mm compared with about 44.73 mm for CK.
Review this difference before finalizing the remaining bus routes.

| Routed pair and endpoints | Positive (mm) | Negative (mm) |
| --- | ---: | ---: |
| CK from U1 to U2 | 25.8350 | 25.8349 |
| CK from U2 to U3 | 18.8991 | 18.9000 |
| CK from U3 to R627 | 9.5012 | 9.5007 |
| DQS0 from U1 to U2 | 26.8965 | 26.8965 |
| DQS1 from U1 to U2 | 15.6500 | 15.6500 |
| DQS2 from U1 to U3 | 50.0272 | 50.0267 |
| DQS3 from U1 to U3 | 39.0794 | 39.0800 |

The table measures planar trace centre lines between pad centres.
The check uses a provisional 0.10 mm limit for each pair per leg and
at each receiver, and checks matching layer sequences and via counts.
The clock changes layers before U2 and again between U2 and U3. DQS0 and DQS3
run on B.Cu, DQS1 and DQS2 on In5. All use 0.20 mm traces.
The DQS1 legs separate around the DQ12 via at (140.0, 73.7) mm. Check
local coupling and differential impedance there during signal-integrity review.
Confirm differential impedance, reference continuity, via stubs, package
delays and inter-lane skew before final tuning. Match each data byte
and its mask to the associated strobe using the resulting timing budget.

The data check compares each DQ and DM length to the mean of the
two strobe lengths. **All 36 traces meet the provisional 0.10 mm
planar target**, including all four masks. The largest difference is
0.067 mm. C601, C602 and C832 were rotated and moved with their vias
to shorten DQ4. Review the decoupling paths and coupling between adjacent
tuning bends on byte 0. Byte 2 uses paired bends to match the longer DQ21
route. Check the added delay relative to the other bytes before accepting
the 50.03 mm strobe length.

| Byte | Within target | Largest difference (mm) |
| --- | ---: | ---: |
| 0 | 9 of 9 | 0.047 |
| 1 | 9 of 9 | 0.048 |
| 2 | 9 of 9 | 0.067 |
| 3 | 9 of 9 | <0.001 |

Run `check_ddr_pairs.py` for individual lengths, via sites and layer
sequences. It enforces the target on all 36 connections. Electrical
timing remains unverified on all four bytes. The measurements exclude
vertical travel, layer-dependent propagation speeds and package delays.

U208 uses the stock TPS51200DRC symbol and 3 × 3 mm VSON footprint.
VIN and EN connect to +3V3. VLDOIN connects to +1V35. Two equal
10 kΩ resistors set REFIN to half of +1V35. VOSNS shares VTT with VO.
REFOUT drives VTTREF separately. See [TI SLUS812E](https://www.ti.com/lit/ds/symlink/tps51200.pdf),
Table 4-1. EN assumes no suspend control. Review sequencing, effective
capacitance under bias and routing of the sense connection before release.

U1–U4 are explicit. Automatic numbering starts at 201 for power,
401 for connectors, 601 for memory 801 for Zynq support parts and 1201 for the AD9361 sheet. Older session notes use previous reference numbers.
From `hardware/cirradio-devboard` run `python3 -m unittest discover -v`
with KiCad 10 CLI and its stock symbol and footprint libraries installed.
The DDR tests export the active hierarchy and a separate memory symbol
to XML. ERC alone missed the old pin mapping and repeated references.

## Power and reset checkpoint

The active design uses KiCad 10 stock parts. U201 is the
[TPS54360B](https://www.ti.com/lit/ds/symlink/tps54360b.pdf) in DDA
with the pin-compatible TPS54360DDA symbol. EN uses internal startup.
The 5 V preregulator has a 3.5 A rating. U204–U207 use the
[TPS62913](https://www.ti.com/lit/ds/symlink/tps62913.pdf) ten-pad RPU
package and 0.8 V feedback reference. Nominal setpoints are 1.8, 1.5,
1.35 and 1.0 V respectively. S-CONF selects 2.2 MHz.

The 5 V supply enables the core converter. Its PG enables 1.8 V.
The 1.8 V PG then enables 1.5 V, DDR and both 200 mA
[ADP7142](https://www.analog.com/media/en/technical-documentation/data-sheets/adp7142.pdf)
regulators. Both sequencing pull-ups use 5 V so startup does not
depend on a downstream 3.3 V supply. U209 is a
[TPS3808G33](https://www.ti.com/lit/ds/symlink/tps3808.pdf) with a
nominal 3.07 V threshold. Its manual reset input watches DDR PG.
VTT and 1.5 V PG are separate status nets.

Before release, check load and
thermal budgets, actual passive ratings, compensation and derating,
jack contact order (assumed pin 3 switch), reset thresholds, ramp timing,
brownout and shutdown against [AMD DS191](https://docs.amd.com/api/khub/documents/0QG6MaFUXxeum~9JNcCOPw/content#page=9).
The processor power budget and decoupling still need a design-specific review.

## Build approach

Schematics are emitted by Python generators that target a small,
grid-aware S-expression builder (`tools/kicad_sch.py`). The builder:

1. Snaps every placement and wire endpoint to the **1.27 mm KiCad
   connection grid** — KiCad will not register a wire-to-pin connection
   off-grid, which is the failure mode the old generators hit.
2. Owns refdes counters so two sub-blocks can't both produce `U10`.
3. Resolves pin absolute coordinates from each part's `.kicad_sym`
   library entry (`tools/symbols.py` lazy-loads from
   `lib/cirradio.kicad_sym` and the KiCad stock symbol directory).
   Wiring helpers (`wire_pin_to_pin`, `wire_pin_to_label`,
   `power_flag`) draw between *resolved* pin positions — the caller
   never types a pin coordinate by hand.

Sub-sheets are each generated by their own `gen_<sheet>.py`.
`gen_toplevel.py` writes the hierarchical top sheet.

## Generation workflow

```bash
cd hardware/cirradio-devboard

# Tell KiCad where its stock symbol / footprint libraries live.
export KICAD9_SYMBOL_DIR=/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols
export KICAD9_FOOTPRINT_DIR=/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints

# Generate sub-sheets, then the top sheet.
python3 gen_ffg900.py
python3 gen_ad9361_symbol.py
python3 radio_pins.py
python3 gen_ad9361.py
python3 gen_power.py
python3 gen_zynq.py
python3 gen_connectors.py
python3 gen_ddr3l.py
python3 gen_toplevel.py
python3 -m unittest discover -v

# Quick connectivity check (kicad-happy must be installed at
# ~/.claude/skills/kicad — see https://github.com/aklofas/kicad-happy).
python3 ~/.claude/skills/kicad/scripts/analyze_schematic.py \
  cirradio-devboard.kicad_pro --text | tail -50

# Hard ERC via KiCad CLI.
kicad-cli sch erc cirradio-devboard.kicad_sch
```

## Historical roadmap and session notes

The checkpoints above supersede these earlier component choices and counts.

| Session | Scope                                                            | Status   |
|---------|------------------------------------------------------------------|----------|
| 1       | Builder + symbol DB + 12 V → 5 V buck (TPS54360B)                | done, ERC 6657 → 7 |
| 2       | Finish ERC = 0 on power sheet; add 3V3 LDO (ADP7142)             | done, ERC = 0 |
| 3       | Add 3V3A LDO + 1V8 / 1V5 / 1V35 / 1V0 TPS62913 bucks             | done, ERC = 0 |
| 4       | VTT (TPS51200), supervisor (TPS3808G01), PG pullups, PS_POR_B    | done, ERC = 0 |
| 5       | Zynq-7045 sheet: units 1 (config/JTAG) + 9 (power/GND), 33 MHz osc, boot/JTAG strapping | done, ERC 0 errors |
| 6       | Connectors sheet: JTAG header + FT232RL USB-UART + USB micro-B    | **done, ERC 0 errors** |
| 6       | DDR3L sheet (2× MT41K256M16, fly-by topology)                    | pending  |
| 7       | AD9361 sheet (LVDS + SPI control)                                | pending  |
| 8       | RF front-end (LNA / PA / T/R switch / BPF)                       | pending  |
| 9       | Connectors + peripherals (HSM slot, GPS, USB, ETH, JTAG, microSD)| pending  |
| 10+     | PCB layout (8-layer stackup, length matching, controlled-Z)      | pending  |
| 11+     | Gerbers, BOM, assembly files                                     | pending  |

## Session 1 deliverables

- `tools/kicad_sch.py`, `tools/symbols.py` — schematic builder + symbol DB
- `sym-lib-table`, `fp-lib-table` — wire local + stock KiCad libraries
- `gen_power.py`, `gen_toplevel.py` — first two generators
- `cirradio-devboard.kicad_pro`, `cirradio-devboard.kicad_sch`, `power.kicad_sch`

## Session 2 deliverables

- **Schematic ERC: 0 violations** (down from 6657 at session start).
- Fixed the geometric routing of C_BOOT (bootstrap cap), the D2 catch
  diode, and the COMP/VSENSE divider so wires terminate at pins instead
  of passing through them.
- Added `via` waypoints and `wire_path()` to the builder so generators
  can force a non-default L-bend when the natural one would touch a
  wrong pin.
- Diagnosed the dominant root cause for the apparent "dangling wire"
  flood: the hierarchical instance path in component instances must be
  `/TOP_UUID/SHEET_REF_UUID/`, not the sub-sheet file's own UUID. The
  builder now takes an `instance_path` argument so each sub-sheet
  emits the correct path.
- Added a 3.3 V LDO stage: ADP7142ARDZ-3.3 from +5 V, with EN pullup,
  SS softstart cap, input/output decoupling, and fixed-output SENSE/ADJ
  jumper to VOUT.
- 12 nets, 33 GND pins, 17 × +5V, 10 × +12V, 10 × +3V3, 0 single-pin
  nets per kicad-happy.
- One remaining kicad-happy warning (RS-001 on +12V) is a known
  false-positive: the kicad-happy schematic parser explicitly skips
  PWR_FLAG components when building nets, so its rail-source audit
  can never see a PWR_FLAG. KiCad's own ERC accepts the same schematic.

## Session 3 deliverables

- Refactored `gen_power.py` with two reusable helpers:
  - `_ldo_adp7142(rail_in, rail_out, value, x, y)` — fixed-output
    Analog Devices low-noise LDO with EN pullup, SS softstart, and
    decoupling.
  - `_buck_tps62913(rail_in, rail_out, r_top, r_bot, x, y)` — TI
    low-noise buck with inductor, feedback divider, EN pullup,
    NR/SS, and PG output stub. FB ref = 0.6 V; output = 0.6 ×
    (1 + R_top/R_bot).
- New `lib/cirradio_power.kicad_sym` with the `+3V3A` power port
  (KiCad's stock library doesn't include the standard `V3A` analog
  variant of `+3V3`); wired into `sym-lib-table`.
- 6 new regulators on the power sheet:
  - U2 ADP7142-3.3 from session 2 — digital +3V3
  - U3 ADP7142-3.3 — analog +3V3A
  - U4 TPS62913, 200k/100k → **+1V8**
  - U5 TPS62913, 150k/100k → **+1V5**
  - U6 TPS62913, 125k/100k → **+1V35** (DDR3L Vdd)
  - U7 TPS62913,  66k5/100k → **+1V0** (Zynq core)
- **155 symbols, 167 wires, 34 nets, 0 single-pin nets, ERC = 0.**

Power-good outputs from the TPS62913 bucks are labeled `PG_1V8`,
`PG_1V5`, etc. — stub global labels carrying the open-drain PG
signal. They'll be tied to the supervisor (session 4) and the Zynq
PS_POR_B input (session 5).

## Session 4 deliverables

The DDR termination circuit from this session was superseded by the
DDR3L checkpoint above. The remaining regulators still need review.

- `_supervisor_tps3808(monitor_rail, reset_label, x, y)` —
  TPS3808G01 reset generator monitoring `+1V0` (the last rail to
  come up). Open-drain `~{RESET}` is pulled up to +3V3 through 10 k
  and brought out as the `PS_POR_B` global label that will feed the
  Zynq's power-on-reset input on the next sheet. 100 nF on the CT
  pin sets the de-glitch / reset-pulse window to ~200 ms.
- `_pg_pullup(label, x, y)` — open-drain PG pull-up to +3V3. Applied
  to `PG_1V8`, `PG_1V5`, `PG_1V35`, `PG_1V0`, `PG_VTT` so each PG
  signal has a defined level when its rail is good.
- `_decouple_signal_row(label, x, y, ...)` — variant of `_decouple_row`
  for non-power-port rails (VTT, VTTREF) that route through plain
  global labels instead of `power:` symbols.
- Added `Package_TO_SOT_SMD` to `fp-lib-table` for the TPS3808 SOT-23-5
  footprint.

**Historical power-sheet state per `analyze_schematic.py`:**

- 197 symbols, 213 wires, 17 labels, 42 nets, 0 single-pin nets
  (the one no-connect on U8.NC is intentional).
- Rails: GND × 114 pins, +5V × 40, +3V3 × 32, +12V × 10,
  +3V3A × 10, +1V35 × 13, +1V0 × 11, +1V8 × 9, +1V5 × 9,
  VTT × 4, VTTREF × 2, PS_POR_B × 2.
- 9 ICs (1 buck + 5 LDOs/bucks + 1 termination LDO + 1 supervisor
  + ADP7142 parent — symbol-table effect), 35 caps, 26 resistors,
  5 inductors, 2 diodes.

Three residual kicad-happy findings unchanged from session 3 — all
non-electrical: DS-001 (no datasheets dir), SS-001 (BOM lacks MPNs),
RS-001 on +12V (kicad-happy parser quirk on PWR_FLAG).

## Session 5 deliverables

First half of the Zynq-7045 sheet — units 1 (config/JTAG) and 9
(power/GND). Cross-sheet labels (DDR, MIO, AD9361 LVDS) land in the
remaining units in future sessions as their consumer sheets come
online.

- **Multi-unit symbol support** added to `tools/kicad_sch.py` and
  `tools/symbols.py`:
  - `PINS_BY_UNIT[lib_id][unit] -> {pin_num: (x, y, ang)}`
  - `Sheet.place(..., unit=N)` accepts a unit; multi-unit refdes
    reuse is allowed when a different unit of the same chip is
    placed.
  - `(unit N)` is emitted in symbol instances and the (instances …)
    path; pin list filtered to that unit.
- **`wire_pin_to_label` direction auto-pick fixed**: previously
  inferred from `pin - symbol_center`, which on densely-packed
  multi-unit symbols (Zynq, body 30 mm tall with side pins) pointed
  labels along the long axis and collided with neighbour pins. Now
  uses the pin's lib-frame angle (which always points toward the
  body interior), so labels naturally lay horizontally on side-pins.
- **New `gen_zynq.py`** (~270 lines) with:
  - Pin-name + pin-type lookup pulled from the lib symbol directly.
  - `_autowire_unit` routes every pin in a unit: `GND` →
    `power:GND`, `VCC*` → mapped rail, `PS_MIO_VREF_*` → GND
    (LVCMOS18 default), `no_connect` pins → no-connect markers,
    everything else → global label with the pin's name and the
    right shape (input/output/bidirectional/passive).
  - `POWER_MAP`: VCCINT/VCCBRAM/VCCPINT → +1V0, VCCAUX/VCCPAUX/VCCPLL
    → +1V8, VCCO_33/34 → +1V8 (AD9361 LVDS), VCCO_12/13 → +3V3.
  - `_zynq_decoupling`: 3 rows of bulk + ceramic per rail near the
    chip. PCB step will fan these out into per-pin caps.
  - `_strap_to`: 10 k strapping for BOOT_MODE = 0011 (QSPI boot,
    matching the on-board S25FL256S) and PS_SRST_B / PROG_B /
    TDI / TMS / TCK / TRST pulled high per UG470.
  - `_ps_clock_oscillator`: DSC1001CI2-33.333 oscillator driving
    PS_CLK.
- `gen_toplevel.py` now hosts the Zynq sub-sheet alongside Power
  Supply; `fp-lib-table` gained `Oscillator`.

**`kicad-cli sch erc cirradio-devboard.kicad_sch`**: 0 errors,
5 warnings — three `isolated_pin_label` on Zynq outputs (DONE,
INIT_B, TDO) that wait for consumer sheets in later sessions, and
two on unplaced units 2–8 (expected, deferred).

**Cumulative state across both sheets**: 368 placements, 372 wires,
56 nets. Largest nets: GND × 236, +1V0 × 75, +3V3 × 72, +1V8 × 49,
+5V × 40.

## Session 6 deliverables

Third sheet: `connectors.kicad_sch` — the two debug interfaces every
bring-up needs (JTAG + USB-UART). Consumes the Zynq's JTAG signals
from session 5 (so TRST / TDI / TMS / TCK / TDO no longer appear as
isolated labels).

- New `gen_connectors.py` (~180 lines) with two blocks:
  - **JTAG header** (J1, 2×7 1.27 mm). Standard Xilinx 14-pin ARM
    layout: VREF/+3V3 + GND on the even side, TRST/TDI/TMS/TCK/TDO
    on the odd side, RTCK no-connected.
  - **USB-UART**: FT232RL (U1) wired to a USB micro-B connector
    (J2). Bus-powered from VBUS; the FT232RL's internal 3V3 LDO
    powers VCCIO (FT_3V3OUT net). 22 Ω series resistors on the
    USB D+/D- pair. Modem-control and CBUS pins are no-connect.
    A 10 k pull-up to FT_3V3OUT on the FT232RL's RXD pin keeps
    UART0_TXD at idle-high until the Zynq's MIO output starts
    driving it.
  - UART signals are named from the host (Zynq) viewpoint:
    `UART0_TXD` and `UART0_RXD` — wired to Zynq MIO48/49 in a
    later session when the MIO unit is placed.
- `gen_toplevel.py` now hosts three sub-sheets (Power Supply,
  Zynq-7045, Connectors & Debug).
- `sym-lib-table` gained `Interface_USB`; `fp-lib-table` gained
  `Connector_PinHeader_1.27mm`.
- Removed the GND PWR_FLAG from `gen_power.py` — the USB connector's
  GND pin is declared `power_out`, so a second source on GND triggered
  a `pin_to_pin` error.

**ERC**: 0 errors, 5 warnings — DONE / INIT_B isolated labels
(Zynq config-status outputs, no consumer yet) and `UART0_RXD` (Zynq
input, only the FT232RL TXD output drives it so far), plus the two
`missing_unit`/`missing_bidi_pin` warnings about Zynq units 2–8 (the
plan since session 5).

**Cumulative state across three sheets**: 393 placements, 417 wires,
82 nets. UART0_TXD has 2 pins (FT232RL RXD + the pull-up); the rest
is unchanged from session 5.

The previous design is available at Git revision `882a65a`. The KiCad files there will not open cleanly.

## Stock library path

Stock symbols / footprints are resolved through `${KICAD9_SYMBOL_DIR}` /
`${KICAD9_FOOTPRINT_DIR}` in `sym-lib-table` / `fp-lib-table`. KiCad sets
these when launched from the GUI; for CLI / scripted runs, export them
as above (the path differs by OS — adjust for your install).
