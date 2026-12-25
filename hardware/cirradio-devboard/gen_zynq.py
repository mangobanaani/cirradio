"""Generate the active XC7Z045 FFG900 sheet using AMD ball functions."""
import csv
from pathlib import Path

from radio_pins import allocation
from gen_power import _nets, _passive
from gen_toplevel import TOP_UUID, SUB_SHEETS
from tools import symbols
from tools.kicad_sch import Sheet

ROOT = Path(__file__).resolve().parent
PART = "ffg900:XC7Z045-FFG900"
POWER = {
    "+1V0": "VCCINT VCCBRAM VCCPINT",
    "+1V8": "VCCAUX VCCPAUX VCCAUX_IO_G0 VCCADC_0 VCCO_33 VCCO_34 VCCO_35",
    "+3V3": "VCCO_0 VCCO_9 VCCO_10 VCCO_11 VCCO_12 VCCO_13 VCCO_MIO0_500 VCCO_MIO1_501 "
            "RSVDVCC1 RSVDVCC2 RSVDVCC3 CFGBVS_0",
    "+1V35": "VCCO_DDR_502",
    "GND": "GND GNDADC_0 VCCBATT_0 VREFN_0 VREFP_0 VN_0 VP_0 "
           "MGTAVCC MGTAVTT MGTVCCAUX MGTAVTTRCAL_112 MGTRREF_112",
}
NETS = {fn:rail for rail,functions in POWER.items() for fn in functions.split()}
NETS.update({
    "VCCPLL":"PS_PLL_1V8", "PS_POR_B_500":"PS_POR_B", "PS_CLK_500":"PS_CLK",
    "PS_SRST_B_501":"PS_SRST_B", "PROGRAM_B_0":"PROG_B", "INIT_B_0":"INIT_B",
    "DONE_0":"DONE", "PS_MIO14_500":"UART0_RXD", "PS_MIO15_500":"UART0_TXD",
    "IO_L3P_T0_DQS_PUDC_B_34":"PUDC_B",
})
NETS.update({fn:"AD_"+signal for fn,_,signal,_ in allocation()})
NETS.update({sig+"_0":sig for sig in ("TCK","TMS","TDI","TDO")})
NETS.update({f"PS_MIO{i}_500":f"MIO{i}" for i in range(2,9)})


def net(fn):
    if fn in NETS:
        return NETS[fn]
    if fn.startswith("PS_DDR_"):
        if fn.startswith("PS_DDR_VREF"):
            return "VTTREF"
        return fn.removeprefix("PS_").removesuffix("_502")
    # No RGMII, external thermal diode, GTX links or PL peripherals in this revision.
    if fn in ("RSVDGND","DXN_0","DXP_0") or fn.startswith(
            ("IO_","PS_MIO","MGTXTX","MGTXRX","MGTREFCLK")):
        return None
    raise ValueError(f"No pin policy for {fn}")


def build():
    ref = next(s["uuid"] for s in SUB_SHEETS if s["file"] == "zynq.kicad_sch")
    sch = Sheet("Zynq-7045", paper="A1", ref_offset=800, company="cirradio",
                uuid="8a8a8a8a-0000-4000-9000-000000000001",
                instance_path=f"/{TOP_UUID}/{ref}")
    with (ROOT/"reference/xc7z045ffg900.csv").open() as source:
        functions = {b:n for b,n,_ in csv.reader(source)}
    units = symbols.PINS_BY_UNIT[PART]
    rows = [(88,(19,17,18,15)), (207,(2,4,8,9)), (303,(10,11,12,14)),
            (392,(1,13,16,3)), (453,(5,6,7))]
    sch.note("XC7Z045-2FFG900I   /   Processor, supplies and bank allocation",420,17,3)
    seen = set()
    for y,row in rows:
        for i,unit in enumerate(row):
            u = sch.place(PART,105+i*205,y,refdes="U1",unit=unit,value="XC7Z045-2FFG900I",
                          footprint="cirradio:FFG900_31x31mm_P1.0mm")
            for ball in units[unit]:
                if ball in seen:
                    raise ValueError(f"Duplicate U1 ball {ball}")
                seen.add(ball)
                label = net(functions[ball])
                if label is None:
                    sch.no_connect(u,ball)
                else:
                    _nets(sch,u,{ball:label})
    if seen != functions.keys():
        raise ValueError("Incomplete U1 package")

    # UG933: cascaded JTAG boot, PLL enabled, both MIO banks at 3.3 V.
    sch.note("MIO 2–8   /   JTAG bring-up and 3.3 V bank straps",82,493,1.8)
    for i in range(7):
        _passive(sch,"R","20k",34+16*i,516,f"MIO{i+2}","GND")
    for i,label in enumerate(["TDI","TMS","TCK","TRST","PS_SRST_B","PROG_B","INIT_B","DONE"]):
        _passive(sch,"R","10k",34+16*i,556,"+3V3",label)

    _passive(sch,"R","1k",155,516,"PUDC_B","+1V8")

    # UG865 Table 1-5, shared auxiliary supply requires a filtered PLL feed.
    bead = sch.place("Device:FerriteBead",212,512,rot=90,value="120R @ 100MHz",
                     footprint="Inductor_SMD:L_0603_1608Metric")
    _nets(sch,bead,{1:"+1V8",2:"PS_PLL_1V8"})
    sch.power_flag_on_pin(bead,"2",direction="down")
    _passive(sch,"C","10u",248,512,"PS_PLL_1V8","GND","0603_1608Metric")
    _passive(sch,"C","1u",265,512,"PS_PLL_1V8","GND")
    osc = sch.place("cirradio:DSC1001CI2-33.333",210,554,value="33.333 MHz",
                    footprint="Oscillator:Oscillator_SMD_Abracon_ASE-4Pin_3.2x2.5mm")
    _nets(sch,osc,{1:"+3V3",2:"GND",3:"PS_CLK",4:"+3V3"})
    _passive(sch,"C","100n",248,554,"+3V3","GND")
    for j,(rail,bulk,ceramic) in enumerate([("+1V0",3,8),("+1V8",2,6),("+3V3",1,4),("+1V35",1,4)]):
        x,y = 312+(j%2)*140,510+42*(j//2)
        for i in range(bulk+ceramic):
            if i < bulk:
                _passive(sch,"C","10u",x+i*10,y,rail,"GND","0805_2012Metric")
            else:
                _passive(sch,"C","100n",x+i*10,y,rail,"GND")
    for i in range(2):
        _passive(sch,"C","10n",580+15*i,515,"VTTREF","GND")

    sch.note("Bring-up configuration",720,449,2.4)
    for i,text in enumerate(["JTAG boot. External flash is not populated.",
                             "AD9361 data on bank 33, SPI and control on bank 34.",
                             "All GTX quads unused. Revisit supplies before enabling GTX.",
                             "DDR3L data and terminations continue on sheet 5."]):
        sch.note(text,720,461+i*8,1.5)
    return sch


if __name__ == "__main__":
    (ROOT/"zynq.kicad_sch").write_text(build().render())
