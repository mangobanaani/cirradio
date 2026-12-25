"""Generate two x16 DDR3L packages and the shared bus terminations."""
import csv
from pathlib import Path

from gen_power import _nets, _passive
from gen_toplevel import TOP_UUID, SUB_SHEETS
from tools.kicad_sch import Sheet

ROOT = Path(__file__).resolve().parent
PART = "Memory_RAM:MT41K256M16HA"


def net(name, chip):
    if name.startswith("DQ"):
        return f"DDR_DQ{16*chip + int(name[2:])}"
    if name.startswith(("LD","UD")):
        lane = 2*chip + int(name.startswith("U"))
        signal = {"DM":"DM","DQS":"DQS_P","DQS#":"DQS_N"}[name[1:]]
        return f"DDR_{signal}{lane}"
    if name.startswith("V"):
        return {"VDD":"+1V35","VDDQ":"+1V35","VSS":"GND","VSSQ":"GND",
                "VREFCA":"VTTREF","VREFDQ":"VTTREF"}[name]
    if name == "ZQ":
        return f"DDR_ZQ{chip}"
    signal = {"CK":"CKP","CK#":"CKN","RESET#":"DRST_B"}.get(name,name)
    return "DDR_"+signal.split("/")[0].replace("#","_B")


def build():
    ref = next(s["uuid"] for s in SUB_SHEETS if s["file"] == "ddr3l.kicad_sch")
    sch = Sheet("DDR3L Memory", company="cirradio", ref_offset=600,
                uuid="8a8a8a8a-0000-4000-9000-000000000004",
                instance_path=f"/{TOP_UUID}/{ref}")
    with (ROOT/"reference/mt41k256m16ha.csv").open() as source:
        pins = {row+c:n for row,*names in csv.reader(source)
                for c,n in zip("123789",names,strict=True)}
    for chip,x in enumerate((67.31,184.15)):
        sch.note(f"U{chip+2}   /   DQ {16*chip} to {16*chip+15}",x,19,2)
        u = sch.place(PART,x,87.63,refdes=f"U{chip+2}",value="MT41K256M16HA-125:E",
                      footprint="Package_BGA:Micron_FBGA-96_9x14mm_Layout9x16_P0.8mm")
        # Hidden supply pins share the endpoint of the visible pin.
        endpoints = {}
        for ball,name in pins.items():
            if name == "NC":
                sch.no_connect(u,ball)
                continue
            label = net(name,chip)
            pos = u.pin_xy(ball)
            if pos in endpoints:
                if endpoints[pos] != label:
                    raise ValueError(f"Conflicting stacked pins at {pos}")
                continue
            endpoints[pos] = label
            _nets(sch,u,{ball:label})
        _passive(sch,"R","240",x-40,135,f"DDR_ZQ{chip}","GND")
        for i in range(10):
            _passive(sch,"C","100n",x-42+9*i,172,"+1V35","GND")
        for i in range(2):
            _passive(sch,"C","10n",x-27+15*i,204,"VTTREF","GND")
            _passive(sch,"C","10u",x+5+15*i,204,"+1V35","GND","0805_2012Metric")

    sch.note("Fly-by termination   /   far end after U3",322,19,2)
    signals = [f"A{i}" for i in range(15)]+[f"BA{i}" for i in range(3)]
    signals += ["CKE","CS_B","ODT","RAS_B","CAS_B","WE_B"]
    for i,signal in enumerate(signals):
        _passive(sch,"R","40",260+18*(i%8),52+48*(i//8),"DDR_"+signal,"VTT")
    _passive(sch,"R","80",265,202,"DDR_CKP","DDR_CKN")
    _passive(sch,"R","4k7",291,202,"DDR_DRST_B","GND")
    _passive(sch,"R","80",325,202,"DDR_VRP","GND")
    _passive(sch,"R","80",350,202,"DDR_VRN","+1V35")
    sch.note("Routing targets   /   AMD UG933, tables 5-7 to 5-11",105,239,2)
    sch.note("40 ohm single-ended, 80 ohm differential. Match each data byte to its own DQS pair.",105,248,1.4)
    sch.note("Keep DCI resistors near U1 and ZQ resistors near the corresponding memory.",105,255,1.4)
    return sch


if __name__ == "__main__":
    (ROOT/"ddr3l.kicad_sch").write_text(build().render())
