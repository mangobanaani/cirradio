"""Generate U4 and its support circuits for digital interface bring-up."""
import csv
from pathlib import Path

from gen_power import _nets, _passive
from gen_toplevel import SUB_SHEETS, TOP_UUID
from radio_pins import allocation
from tools import symbols
from tools.kicad_sch import Sheet

ROOT = Path(__file__).resolve().parent
PART = "ad9361:AD9361BBCZ"
DIGITAL = {signal for _,_,signal,_ in allocation()}


def net(name):
    if name.startswith(("P0_", "P1_")):
        name = name.split("/")[1]
    if name in DIGITAL:
        return "AD_"+name
    if name.startswith(("VSS","CTRL_IN","RX1","RX2","TX_MON")) or name in (
            "AUXADC","TEST/ENABLE","SYNC_IN","RX_EXT_LO_IN","TX_EXT_LO_IN"):
        return "GND"
    if name.startswith(("GPO_", "CTRL_OUT", "AUXDAC")) or name in ("NC","XTALP","CLK_OUT"):
        return None
    if name.startswith(("VDDA1P3","VDDD1P3")) or name == "VDD_GPO":
        return "AD_1V3"
    if name == "VDD_INTERFACE":
        return "+1V8"
    for side in ("RX","TX"):
        if name in (side+"_VCO_LDO_OUT","VDDA1P1_"+side+"_VCO"):
            return side+"_VCO_1V1"
    if name.startswith(("TX1","TX2")) or name in ("RBIAS","XTALN"):
        return "AD_"+name
    raise ValueError(f"Unassigned AD9361 function {name}")


def build():
    ref = next(s["uuid"] for s in SUB_SHEETS if s["file"] == "ad9361.kicad_sch")
    sch = Sheet("AD9361 Interface", paper="A2", company="cirradio", ref_offset=1200,
                uuid="8a8a8a8a-0000-4000-9000-000000000005",
                instance_path=f"/{TOP_UUID}/{ref}")
    with (ROOT/"reference/ad9361.csv").open() as source:
        pins = {b:n for b,n,_ in csv.reader(source)}
    for unit,x,y,title in [(2,100,72,"LVDS   /   bank 33"), (3,295,72,"Control   /   bank 34"),
                           (4,490,80,"Supply and ground"), (1,100,180,"Analog and reference")]:
        sch.note(title,x, y-(55 if unit == 4 else 42),2.5)
        u = sch.place(PART,x,y,unit=unit,refdes="U4",value="AD9361BBCZ",
                      footprint="cirradio:BGA-144_12x12_0.8mm")
        for ball in symbols.PINS_BY_UNIT[PART][unit]:
            label = net(pins[ball])
            if label is None:
                sch.no_connect(u,ball)
            else:
                _nets(sch,u,{ball:label})

    sch.note("Control defaults during FPGA configuration",295,125,2)
    for i,name in enumerate(("RESETB","SPI_ENB","SPI_CLK","SPI_DI","ENABLE","TXNRX","EN_AGC")):
        bias = "+1V8" if name in ("RESETB","SPI_ENB") else "GND"
        _passive(sch,"R","10k",222+24*i,161,"AD_"+name,bias)

    # ADI UG-570, external clock on XTALN, XTALP floating.
    sch.note("External 40 MHz reference   /   50 ohm input",292,210,2)
    jack = sch.place("Connector:Conn_Coaxial",335,248,value="REF IN",
                     footprint="Connector_Coaxial:SMA_Amphenol_132134_Vertical")
    _nets(sch,jack,{1:"REF_40M",2:"GND"})
    _passive(sch,"R","49R9",285,248,"REF_40M","GND")
    _passive(sch,"C","1n",251,248,"REF_40M","AD_XTALN")
    sch.note("Limit the signal at M12 to 1.3 V peak-to-peak.",292,282,1.4)
    _passive(sch,"R","14k3 1%",52,251,"AD_RBIAS","GND")

    # Individual links allow later removal for RF matching. No RF path is populated.
    sch.note("Unused TX ports   /   remove links before matching",118,293,2)
    for i,name in enumerate(sorted(n for n in pins.values() if n.startswith(("TX1","TX2")))):
        _passive(sch,"R","0",38+22*i,333,"AD_"+name,"AD_1V3")
    sch.note("RX inputs grounded. No antenna or RF test port on this revision.",118,365,1.5)

    sch.note("VCO regulator bypass",490,146,2)
    for i,side in enumerate(("RX","TX")):
        x = 430+i*91
        _passive(sch,"R","1",x,182,side+"_VCO_1V1",side+"_VCO_RC")
        _passive(sch,"C","1u",x+28,182,side+"_VCO_RC","GND","0603_1608Metric")

    sch.note("Local bypass   /   one 100 nF per external supply ball",490,225,2)
    supplies = [(b,net(n)) for b,n in pins.items() if n.startswith("VDD") and not n.startswith("VDDA1P1")]
    for i,(ball,rail) in enumerate(supplies):
        x,y = 403+(i%7)*27,267+(i//7)*51
        _passive(sch,"C","100n",x,y,rail,"GND")
        sch.note(ball,x,y+16,1.2)
    for i,ball in enumerate(("J3","K3")):
        _passive(sch,"C","10u",410+i*35,363,"AD_1V3","GND","0805_2012Metric")
        sch.note(ball,410+i*35,379,1.2)
    sch.note("Interface bring-up only",289,324,2.4)
    sch.note("SPI0 via EMIO. Configure LVDS mode in the transceiver.",289,337,1.5)
    sch.note("The power sheet provides AD_1V3 from U210.",289,347,1.5)
    return sch


if __name__ == "__main__":
    (ROOT/"ad9361.kicad_sch").write_text(build().render())
