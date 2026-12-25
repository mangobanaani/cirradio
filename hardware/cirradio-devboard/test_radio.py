"""Cross-check the exported hierarchy, manufacturer ball lists and Vivado constraints."""
import csv
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent
FPGA = ROOT.parents[1] / "fpga"


class RadioTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"board.xml"
            subprocess.run(["kicad-cli","sch","export","netlist","--format","kicadxml",
                            "-o",str(out),str(ROOT/"cirradio-devboard.kicad_sch")],check=True)
            tree = ET.parse(out)
        cls.parts = {p.get("ref"):p for p in tree.findall("./components/comp")}
        cls.nets = {(n.get("ref"),n.get("pin")):net.get("name")
                    for net in tree.findall("./nets/net") for n in net.findall("node")}
        with (ROOT/"reference/xc7z045ffg900.csv").open() as source:
            cls.soc = {b:n for b,n,_ in csv.reader(source)}
        with (ROOT/"reference/ad9361.csv").open() as source:
            cls.radio = {b:n.split("/")[-1] if n.startswith(("P0_","P1_")) else n
                         for b,n,_ in csv.reader(source)}

    def test_supply(self):
        self.assertIn("U4",self.parts)
        self.assertCountEqual([p.get("num") for p in self.parts["U4"].findall("./units/unit/pins/pin")],
                              self.radio.keys())
        for b,n in self.radio.items():
            if n.startswith(("VDDA1P3","VDDD1P3","VDD_GPO")):
                self.assertEqual(self.nets["U4",b],"AD_1V3",b)
            if n.startswith("VSS") or b == "C4":
                self.assertEqual(self.nets["U4",b],"GND",b)
        self.assertEqual(self.nets["U4","H12"],"+1V8")
        for a,b in [("A11","B11"),("G3","G2")]:
            self.assertEqual(self.nets["U4",a],self.nets["U4",b])
            self.assertNotEqual(self.nets["U4",a],"AD_1V3")
        self.assertEqual(self.nets["U210","3"],"AD_1V3")
        self.assertEqual(self.nets["U210","1"],"PG_1V8")
        fb = self.nets["U210","9"]
        for net,value in [("AD_1V3","5k"),("GND","8k")]:
            self.assertEqual([p.findtext("value") for r,p in self.parts.items()
                              if r.startswith("R") and {self.nets[r,"1"],self.nets[r,"2"]} == {fb,net}],[value])

    def test_pinout(self):
        xdc = (FPGA/"constraints/pinout.xdc").read_text()
        self.assertNotIn("TBD",xdc)
        records = re.findall(r'set_property -dict \{PACKAGE_PIN (\w+) IOSTANDARD (\w+)(.*?)\} \[get_ports \{([^}]+)\}\]',xdc)
        self.assertEqual(len(records),40)
        self.assertEqual(len({r[0] for r in records}),40)
        self.assertEqual(len({r[3] for r in records}),40)
        pairs = {}
        for ball,standard,flags,port in records:
            name = self.soc[ball]
            lane = re.fullmatch(r'p0_(d|tx)_([pn])\[(\d)\]',port)
            if lane:
                direction = "RX" if lane[1] == "d" else "TX"
                signal = f"{direction}_D{lane[3]}_{lane[2].upper()}"
            else:
                signal = port.removeprefix("ad_").upper()
            ad_ball, = [b for b,n in self.radio.items() if n == signal]
            self.assertEqual(self.nets["U1",ball],self.nets["U4",ad_ball],signal)
            self.assertEqual(self.nets["U1",ball],"AD_"+signal)
            if port.startswith("ad_"):
                self.assertTrue(name.endswith("_34"))
                self.assertEqual(standard,"LVCMOS18")
                continue
            self.assertEqual(standard,"LVDS")
            self.assertTrue(name.endswith("_33"))
            pair,pol = re.match(r"IO_L(\d+)([PN])_",name).groups()
            self.assertEqual(pol,signal[-1])
            self.assertEqual(pairs.setdefault(signal[:-2],pair),pair)
            self.assertEqual("DIFF_TERM TRUE" in flags,signal.startswith(("DATA_CLK","RX_")))
            if signal.startswith("DATA_CLK"):
                self.assertIn("MRCC",name)
        self.assertEqual(len(pairs),16)
        rtl = (FPGA/"src/ad9361_if/ad9361_if.sv").read_text()
        self.assertNotIn("LVDS_25",rtl)

    def test_control_defaults_and_reference(self):
        def link(a,b,value):
            matches = [p.findtext("value") for r,p in self.parts.items()
                       if r.startswith(("R","C")) and
                       {self.nets.get((r,"1")),self.nets.get((r,"2"))} == {a,b}]
            self.assertEqual(matches,[value],(a,b))
        link("AD_RESETB","+1V8","10k")
        link("AD_RBIAS","GND","14k3 1%")
        link("REF_40M","GND","49R9")
        link("REF_40M","AD_XTALN","1n")
        self.assertEqual(self.nets["U4","M12"],"AD_XTALN")
        for b in ["M11","A3","M3"]:
            self.assertIn("unconnected",self.nets["U4",b])
        for side in ("RX","TX"):
            link(side+"_VCO_1V1",side+"_VCO_RC","1")
            link(side+"_VCO_RC","GND","1u")
        for b,name in self.radio.items():
            if name.startswith(("RX1","RX2")):
                self.assertEqual(self.nets["U4",b],"GND")
            if name.startswith(("TX1","TX2")):
                link(self.nets["U4",b],"AD_1V3","0")

    def test_xdc_board_ports(self):
        from radio_pins import constraints
        xdc = FPGA/"constraints/pinout.xdc"
        self.assertEqual(xdc.read_text(),constraints())
        rtl = (FPGA/"src/ad9361_if/ad9361_board.sv").read_text()
        # Evaluate Tcl quoting and bus indices, without claiming Vivado placement.
        script = """
        proc get_ports {name} {return $name}
        proc set_property {flag props name} {
            if {$flag ne "-dict"} {error "expected -dict"}
            puts "$name [dict get $props PACKAGE_PIN]"
        }
        if {[catch {source pinout.xdc} msg]} {puts stderr $msg; exit 1}
        """
        lines = subprocess.run(["tclsh"],input=script,cwd=xdc.parent,text=True,
                               capture_output=True,check=True).stdout.splitlines()
        ports = {line.split()[0] for line in lines}
        self.assertEqual(len(ports),40)
        for port in ports:
            base = port.split("[")[0]
            width = r"\[5:0\]\s+" if "[" in port else ""
            self.assertRegex(rtl,rf"(?:input|output)\s+logic\s+{width}{base}\b")
        self.assertIn(".data_clk_buffered",rtl)
