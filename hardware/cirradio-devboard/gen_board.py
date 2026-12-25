"""Generate a fresh placement draft from a KiCad XML netlist. Requires KiCad 10 Python."""
from pathlib import Path
import argparse
import xml.etree.ElementTree as ET
import pcbnew as pcb

ROOT = Path(__file__).resolve().parent
STOCK = Path(pcb.__file__).resolve().parents[7]/'SharedSupport'/'footprints'


def placements():
    """Board-local millimetres. Keep all designators explicit for change review."""
    result = {}

    def put(ref,x,y,angle=0,back=False):
        if ref in result:
            raise ValueError(f'Duplicate placement {ref}')
        result[ref] = x,y,angle,back

    def row(prefix,start,count,x,y,dx,dy=0,angle=90,back=False):
        for i in range(count):
            put(prefix+str(start+i),x+dx*i,y+dy*i,angle,back)

    # Bank 502 faces the memories. Banks 33 and 34 face the transceiver.
    put('U1',83,49)
    for i,x in enumerate((111,128.5)):
        put(f'U{i+2}',x,36,90)
        row('C',601+i*14,5,x-5,33,2.5,back=True)
        row('C',606+i*14,5,x-5,39,2.5,back=True)
        put(f'C{611+i*14}',x-4,36,90,True)
        put(f'C{613+i*14}',x+4,36,90,True)
        row('C',612+i*14,1,x-3,44,0)
        put(f'C{614+i*14}',x+3,44,90)
        put(f'R{601+i}',x+1,36,0,True)
    # Far end of the command bus, with VTT regulator adjacent.
    for i in range(3):
        row('R',603+8*i,8,138+3*i,29,0,1.65,0)
    put('R627',141,43)
    put('R628',101.4,39)
    row('R',629,2,100.8,43,0,1.8,0)
    put('U208',143,50)
    row('R',213,2,138,49,0,2,0)
    put('R223',148,48)
    put('C242',140,46,90)
    put('C243',147,51,90)
    row('C',244,2,142,46,2)
    row('C',246,3,140,54,2.2)
    put('C249',147,54)

    # Back-side local bypass. Keep the centre available for BGA escape vias.
    for start,count,x,y in [(804,3,76,45),(807,8,74,51),(815,2,87,45),
                            (817,6,79,55),(823,1,77,39),(824,4,81,39),
                            (828,1,93,42),(829,4,88,36),(833,2,96,39)]:
        row('C',start,count,x,y,2.5,back=True)
    put('FB801',92,47.5,90,True)
    put('C801',95,47.5,90,True)
    put('C802',88,48,90,True)
    put('Y801',93,27)
    put('C803',96.5,27,90)
    row('R',801,7,75,29,2.15)
    row('R',808,8,76,69,2)
    put('R816',67,29)

    # AD9361 reference, local bypass and unused-port links.
    put('U4',49,33)
    put('J1201',32,41)
    put('C1201',40,41)
    put('R1208',37.5,42.5,90)
    put('R1209',45,40.5)
    row('R',1201,7,57,28,0,1.7,0)
    for i in range(2):
        row('R',1210+4*i,4,47,25.5+15*i,2)
    put('R1218',41,32)
    put('C1202',41,34)
    put('R1219',55,25.5,90)
    put('C1203',57.5,25.5,90)
    for i in range(2):
        row('C',1204+7*i,7-i,43,30+6*i,2,back=True)
    row('C',1217,2,47,33,4,angle=0,back=True)

    # DC input and 5 V stage. The barrel opening faces the left edge.
    put('J201',14.25,75)
    put('D201',21.7,74,180)
    put('C201',28.25,74,90)
    put('C202',30,74,90)
    put('U201',35,75)
    put('C203',40.5,74,90)
    put('D202',40,84.6,0)
    put('L201',51,75)
    put('C205',59,75,90)
    row('C',206,2,61.5,74,0,2,0)
    put('R201',30,78,90)
    put('R202',37,79.5)
    put('R203',34,83)
    put('R204',35,80,90)
    put('C204',33,80,90)

    # Local cells for the 1.8, 1.5, DDR, core and AD9361 supplies.
    for u,x,y,cap,divider,pg in [(204,51,58,218,205,219),(205,26,57,224,207,220),
                                 (206,119,58,230,209,221),(207,108,74,236,211,222),
                                 (210,24,24,252,216,218)]:
        put(f'U{u}',x,y,180)
        put(f'L{u-2 if u<210 else 206}',x+5.5,y)
        put(f'C{cap}',x-3,y)
        row('C',cap+1,2,x-2,y+3.5,2)
        row('C',cap+3,3,x+10.75,y-2,0,2,0)
        row('R',divider,2,x-2,y-3,2)
        put(f'R{pg}',x+2.5,y+5.25,90)
    for i,x in enumerate((24,44)):
        put(f'U{202+i}',x,92)
        put(f'C{208+5*i}',x+2,96)
        for side in (-1,1):
            row('C',210+5*i+side,2,x+side*6,92,side*2.5)
    put('U209',108,23)
    put('R215',104,23,90)
    put('C250',111.5,23,90)
    put('C251',108,19.5)

    # Service connectors. Micro-B footprint marks its PCB edge at y=2.67.
    put('J401',63,85)
    put('J402',82,97.33)
    put('U401',86,84,-90)
    row('R',402,2,82,91.5,1.8)
    put('R401',76,97)
    put('R404',93,87,90)
    put('R405',93,82,90)
    put('C401',91,90.5)
    put('C402',78.5,85,90)
    return result


def point(x,y):
    return pcb.VECTOR2I(pcb.FromMM(x+40),pcb.FromMM(y+40))


def outline(board):
    corners = [(0,0),(160,0),(160,100),(0,100)]
    for start,end in zip(corners,corners[1:]+corners[:1]):
        shape = pcb.PCB_SHAPE(board)
        shape.SetShape(pcb.SHAPE_T_SEGMENT)
        shape.SetLayer(pcb.Edge_Cuts)
        shape.SetStart(point(*start))
        shape.SetEnd(point(*end))
        shape.SetWidth(pcb.FromMM(0.05))
        board.Add(shape)
    for x,y in [(5,5),(155,5),(155,95),(5,95)]:
        hole = pcb.PCB_SHAPE(board)
        hole.SetShape(pcb.SHAPE_T_CIRCLE)
        hole.SetLayer(pcb.Edge_Cuts)
        hole.SetCenter(point(x,y))
        hole.SetEnd(point(x+1.6,y))
        hole.SetWidth(pcb.FromMM(0.05))
        board.Add(hole)


def marking(board,text,x,y,size=1.0):
    label = pcb.PCB_TEXT(board)
    label.SetLayer(pcb.F_SilkS)
    label.SetText(text)
    label.SetPosition(point(x,y))
    label.SetTextSize(pcb.VECTOR2I(pcb.FromMM(size),pcb.FromMM(size)))
    label.SetTextThickness(pcb.FromMM(max(.15,size*.16)))
    board.Add(label)


def legends(board):
    marking(board,"CIRRADIO",25,9,3)
    marking(board,"SDR DEVELOPMENT BOARD    /    REV A",33,14,1.05)
    marking(board,"PLACEMENT ONLY   -   DO NOT FABRICATE",126,93,1.05)
    marking(board,"12V DC",9,66)
    marking(board,"JTAG",63,81)
    marking(board,"USB UART",82,76)
    marking(board,"40 MHz REF",32,48)
    marking(board,"U1   ZYNQ-7045",83,22,1.35)
    marking(board,"U2    DDR3L",111,27)
    marking(board,"U3    DDR3L",128.5,27)
    marking(board,"U4   AD9361",49,21)
    for x,y,name in [(51,51,"1V8"),(26,50,"1V5"),(119,51,"1V35"),
                     (108,67,"1V0"),(24,17,"1V3"),(143,59,"VTT"),(51,66,"5V")]:
        marking(board,name,x,y)


def ground_planes(board,gnd):
    # Recess copper at the four mounting locations, leaving a 9 mm square.
    perimeter = [(9,0.5),(151,0.5),(151,9),(159.5,9),(159.5,91),(151,91),
                 (151,99.5),(9,99.5),(9,91),(0.5,91),(0.5,9),(9,9)]
    for layer in (pcb.In1_Cu,pcb.In6_Cu):
        plane = pcb.ZONE(board)
        plane.SetLayer(layer)
        plane.SetNet(gnd)
        plane.SetZoneName("GND reference")
        plane.SetLocalClearance(pcb.FromMM(.2))
        plane.SetMinThickness(pcb.FromMM(.2))
        for x,y in perimeter:
            plane.AppendCorner(point(x,y),-1)
        board.Add(plane)


def add_stackup(path):
    """Provisional symmetric build-up. Replace with the fabricator's approved stack."""
    layers = ['(stackup', '(layer "F.SilkS" (type "Top Silk Screen"))',
              '(layer "F.Paste" (type "Top Solder Paste"))',
              '(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))']
    for i,depth in enumerate((0.1,0.2,0.1,0.5,0.1,0.2,0.1)):
        copper = f'In{i}.Cu' if i else 'F.Cu'
        kind,dk = ('core',4.5) if i%2 else ('prepreg',4.2)
        layers.append(f'(layer "{copper}" (type "copper") (thickness 0.035))')
        layers.append(f'(layer "dielectric {i+1}" (type "{kind}") (thickness {depth}) '
                      f'(material "FR4") (epsilon_r {dk}))')
    layers.extend(['(layer "B.Cu" (type "copper") (thickness 0.035))',
                   '(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))',
                   '(layer "B.Paste" (type "Bottom Solder Paste"))',
                   '(layer "B.SilkS" (type "Bottom Silk Screen"))',
                   '(copper_finish "ENIG")', '(dielectric_constraints no)', ')'])
    text = path.read_text()
    if '(stackup' in text or text.count('(setup\n') != 1:
        raise ValueError('Expected an empty KiCad 10 stackup')
    path.write_text(text.replace('(setup\n','(setup\n'+'\n'.join(layers)+'\n'))


def generate(xml,stock,output):
    if output.exists():
        raise FileExistsError(f'Choose a new draft path to preserve layout edits: {output}')
    tree = ET.parse(xml)
    plan = placements()
    components = {c.get('ref'):c for c in tree.findall('./components/comp')}
    if plan.keys() != components.keys():
        raise ValueError(f'Placement mismatch: {components.keys() ^ plan.keys()}')
    board = pcb.BOARD()
    board.SetCopperLayerCount(8)
    outline(board)
    legends(board)
    pins = {}
    for net in tree.findall('./nets/net'):
        info = pcb.NETINFO_ITEM(board,net.get('name'))
        board.Add(info)
        if net.get("name") == "GND":
            ground_planes(board,info)
        for node in net.findall('node'):
            key = node.get('ref'),node.get('pin')
            if key in pins:
                raise ValueError(f'Duplicate node {key}')
            pins[key] = info,node
    for ref,comp in components.items():
        lib_id = comp.findtext('footprint')
        lib,name = lib_id.split(':')
        folder = ROOT/'lib' if lib=='cirradio' else stock
        fp = pcb.FootprintLoad(str(folder/(lib+'.pretty')),name)
        if not fp:
            raise ValueError(f'Missing footprint {lib_id}')
        fp.SetFPIDAsString(lib_id)
        fp.SetReference(ref)
        fp.SetValue(comp.findtext('value'))
        path = comp.find('sheetpath').get('tstamps')+comp.findtext('tstamps').split()[0]
        fp.SetPath(pcb.KIID_PATH(path))
        fields = {p.get('name'):p.get('value') for p in comp.findall('property')}
        fp.SetSheetname(fields['Sheetname'])
        fp.SetSheetfile(fields['Sheetfile'])
        x,y,angle,back = plan[ref]
        fp.SetPosition(point(x,y))
        board.Add(fp)
        if back:
            fp.Flip(point(x,y),pcb.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(angle)
        fp.Reference().SetLayer(pcb.B_Fab if back else pcb.F_Fab)
        fp.Value().SetVisible(False)
        assigned = set()
        for pad in fp.Pads():
            number = pad.GetNumber()
            # FT232RL SSOP has two NC leads omitted by the stock symbol.
            if not number or (ref=='U401' and number in ('8','24')):
                continue
            info,node = pins[ref,number]
            pad.SetNet(info)
            pad.SetPinFunction(node.get('pinfunction',''))
            pad.SetPinType(node.get('pintype',''))
            assigned.add((ref,number))
        for key in assigned:
            del pins[key]
    if pins:
        raise ValueError(f'Unplaced nodes: {list(pins)}')
    if not pcb.SaveBoard(str(output),board):
        raise RuntimeError('Board write failed')
    add_stackup(output)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('xml',type=Path)
    cli.add_argument('output',type=Path)
    cli.add_argument('--stock',type=Path,default=STOCK)
    args = cli.parse_args()
    generate(args.xml,args.stock,args.output)
