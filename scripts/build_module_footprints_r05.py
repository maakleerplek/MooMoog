#!/usr/bin/env python3
"""Generate footprints for purchased modules (R0.5) and install them on the boards.

Modules: ESP32-S3-DevKitC-1 (ARCELI clone), MCP23017 65 x 19 mm module, HW-178 CD74HC4067 module, GY-PCM5102 DAC
module, and the wire pads for the 6.35 mm panel-mounted main output jack. Pad numbers are the design-master pin
numbers, so the completion audit and net assignment need no mapping table. Sources per module are in the
docstrings of the generator functions and in hardware/split-r0.5/footprint-status.md.

ESP32-S3-DevKitC-1 source: Espressif v1.1 dimension drawing (docs/sources/esp32-s3-devkitc-1/DXF_*.pdf/.dxf):
board 25.40 mm wide, 62.74 mm long, header pins 1.27 mm from the long edges -> rows 22.86 mm apart, 2.54 mm pitch,
22 pins per row, pin 1 centre 1.27 mm from the antenna-end edge, USB ports at the other end (about 8 mm beyond the
last pin). Pin names from the Espressif user guide (J1 left, J3 right, antenna up, USB down, seen from the top).
The USB-C outlines are read off the drawing (+/-0.5 mm) and are only used for keep-out / fab layers.
The ARCELI clone is assumed to match; verify the row spacing with a caliper before milling.
Origin = board centre. Usage: python3 build_module_footprints_r05.py [--apply]   (--apply needs KiCad's pcbnew)
"""
import sys, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1] / 'hardware/split-r0.5'
FONT = '(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)'
U = lambda s: str(uuid.uuid5(uuid.NAMESPACE_URL, 'split-r05/module/' + s))


def line(a, b, layer, w, tag):
    return f'\t(fp_line\n\t\t(start {a[0]:.3f} {a[1]:.3f})\n\t\t(end {b[0]:.3f} {b[1]:.3f})\n\t\t(stroke\n\t\t\t(width {w})\n\t\t\t(type default)\n\t\t)\n\t\t(layer "{layer}")\n\t\t(uuid "{U(tag)}")\n\t)\n'


def rect(x1, y1, x2, y2, layer, w, tag):
    p = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
    return ''.join(line(p[i], p[(i + 1) % 4], layer, w, f'{tag}{i}') for i in range(4))


def prop(k, v, layer, tag):
    return f'\t(property "{k}" "{v}"\n\t\t(at 0 0 0)\n\t\t(layer "{layer}")\n\t\t(hide yes)\n\t\t(uuid "{U(tag + k)}")\n\t\t{FONT}\n\t)\n'


def pad(n, x, y, tag, d=1.0, s=1.7, shape='circle'):
    return f'\t(pad "{n}" thru_hole {shape}\n\t\t(at {x:.3f} {y:.3f})\n\t\t(size {s} {s})\n\t\t(drill {d})\n\t\t(layers "*.Cu" "*.Mask")\n\t\t(remove_unused_layers no)\n\t\t(uuid "{U(tag)}")\n\t)\n'


def head(name, desc, ref='U', val=''):
    return (f'(footprint "{name}"\n\t(version 20241229)\n\t(generator "pcbnew")\n\t(generator_version "9.0")\n\t(layer "F.Cu")\n'
            + prop('Reference', ref, 'F.SilkS', name) + prop('Value', val or name, 'F.Fab', name) + prop('Datasheet', '', 'F.Fab', name) + prop('Description', desc, 'F.Fab', name))


ESP = 'ESP32-S3-DevKitC-1_Module'
J1 = ['3V3', '3V3', 'RST', 'GPIO4', 'GPIO5', 'GPIO6', 'GPIO7', 'GPIO15', 'GPIO16', 'GPIO17', 'GPIO18', 'GPIO8', 'GPIO3', 'GPIO46',
      'GPIO9', 'GPIO10', 'GPIO11', 'GPIO12', 'GPIO13', 'GPIO14', '5V', 'GND']
J3 = ['GND', 'TX', 'RX', 'GPIO1', 'GPIO2', 'GPIO42', 'GPIO41', 'GPIO40', 'GPIO39', 'GPIO38', 'GPIO37', 'GPIO36', 'GPIO35', 'GPIO0',
      'GPIO45', 'GPIO48', 'GPIO47', 'GPIO21', 'GPIO20', 'GPIO19', 'GND', 'GND']
W, L, PITCH, ROWS, EDGE = 25.4, 62.74, 2.54, 22.86, 1.27


def esp32():
    cy = L / 2
    top = -cy + EDGE                      # y of pin 1 relative to the board centre
    s = head(ESP, 'ESP32-S3-DevKitC-1 (Espressif v1.1 drawing): rows 22.86 mm apart, 22 pins/row, 2.54 pitch. Antenna up, USB down.', 'MCU', 'ESP32-S3 DevKitC-1')
    s += rect(-W / 2, -cy, W / 2, cy, 'F.Fab', 0.1, 'board')
    s += rect(-W / 2 - 0.3, -cy - 0.3, W / 2 + 0.3, cy + 0.3, 'F.CrtYd', 0.05, 'crt')
    s += rect(-W / 2, -cy, W / 2, cy, 'F.SilkS', 0.12, 'silk')
    s += rect(-4.5 - 4.5, cy - 7.5, -4.5 + 4.5, cy + 0.0, 'F.Fab', 0.1, 'usb1') + rect(5.6 - 4.5, cy - 7.5, 5.6 + 4.5, cy, 'F.Fab', 0.1, 'usb2')
    for i, n in enumerate(J1):
        s += pad(n, -ROWS / 2, top + i * PITCH, f'j1{i}', shape='rect' if i == 0 else 'circle')
    for i, n in enumerate(J3):
        s += pad(n, ROWS / 2, top + i * PITCH, f'j3{i}')
    s += line((-ROWS / 2 - 1.5, top - 1.4), (-ROWS / 2 + 1.5, top - 1.4), 'F.SilkS', 0.12, 'pin1')
    return s + ')\n'



def circ(x, y, r, layer, w, tag):
    return (f'\t(fp_circle\n\t\t(center {x:.3f} {y:.3f})\n\t\t(end {x + r:.3f} {y:.3f})\n\t\t(stroke\n\t\t\t(width {w})\n\t\t\t(type default)\n\t\t)\n'
            f'\t\t(fill no)\n\t\t(layer "{layer}")\n\t\t(uuid "{U(tag)}")\n\t)\n')


def text(t, x, y, layer, tag, size=1.0):
    return (f'\t(fp_text user "{t}"\n\t\t(at {x:.3f} {y:.3f} 0)\n\t\t(layer "{layer}")\n\t\t(uuid "{U(tag)}")\n'
            f'\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {size} {size})\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n')


def outline(name, w, h, holes=()):
    """Module board outline on Fab and SilkS, courtyard 0.3 mm outside, mounting holes drawn (not drilled)."""
    # No silkscreen outline: the modules hang under the controls on sockets, so their outline crosses other pads.
    s = rect(-w / 2, -h / 2, w / 2, h / 2, 'F.Fab', 0.1, name + 'fab')
    s += rect(-w / 2 - 0.3, -h / 2 - 0.3, w / 2 + 0.3, h / 2 + 0.3, 'F.CrtYd', 0.05, name + 'crt')
    for i, (x, y) in enumerate(holes):
        s += circ(x, y, 1.6, 'F.Fab', 0.1, f'{name}hole{i}')
    return s


def pads(name, items, d, size):
    """items: (pad name, x, y); first item gets a square pad (pin-1 marker)."""
    return ''.join(pad(n, x, y, f'{name}{i}', d=d, s=size, shape='rect' if i == 0 else 'circle') for i, (n, x, y) in enumerate(items))


# --- MCP23017 module, 65.3 x 19.4 mm -------------------------------------------------------------------------------
MCP = 'MCP23017_Module_65x19_1x20_2x7'


def mcp23017():
    """Generic green "MCP23017 I2C 16-bit I/O expander" module (Amazon B0F8Q1TGYZ, same board as Probots PRO4864 /
    Motorobit ELK.MDL.01.000070). Source: the vendors' dimension photo (65.3 x 19.4 mm, labels readable) and pinout
    photo. Hole centres were measured on the dimension photo with a projective fit of all 34 pad centres: assuming
    2.54 mm pitch, the 2x7 block sits 3.5 pitches (8.89 mm) beyond the last pin of the 20-pin row and its VCC row is in
    line with that row (fit residual 0.04 mm rms; neighbouring hypotheses +/-0.25 pitch are 2.5x worse). Board
    outline and the two M3 holes are from the same fit, +/-0.3 mm.
    20-pin row, seen from the component side with the row at the bottom, left to right:
    PA7..PA0, GND, VCC, PB0..PB7, GND, VCC. 2x7 block at the right end, both columns carry the same signal per row
    (pass-through for chaining), top to bottom: ITB, ITA, RST, SDA, SCL, GND, VCC.
    A0-A2 are NOT on a header: they are set with 0-ohm resistors on the module (left of the chip)."""
    W, H, P = 65.3, 19.4, 2.54
    x0, yrow = -30.42, 7.62                      # PA7 position relative to the board centre
    row = ['GPA7', 'GPA6', 'GPA5', 'GPA4', 'GPA3', 'GPA2', 'GPA1', 'GPA0', 'VSS', 'VDD',
           'GPB0', 'GPB1', 'GPB2', 'GPB3', 'GPB4', 'GPB5', 'GPB6', 'GPB7', 'VSS', 'VDD']
    blk = ['VDD', 'VSS', 'SCL', 'SDA', 'RESET', 'INTA', 'INTB']   # from the row line upwards
    items = [(n, x0 + i * P, yrow) for i, n in enumerate(row)]
    for c in range(2):
        items += [(n, x0 + (19 + 3.5 + c) * P, yrow - k * P) for k, n in enumerate(blk)]
    s = head(MCP, 'MCP23017 module 65.3x19.4 mm: 1x20 I/O row + 2x7 control block (both columns bussed). From vendor dimension photo; A0-A2 are 0R straps on the module.', 'IO', 'MCP23017 module')
    s += outline('mcp', W, H, [(-27.78, -3.33), (15.94, -3.33)])
    s += pads('mcp', items, 1.1, 1.9)
    s += text('A0-A2: 0R straps on module', -14.0, -3.3, 'F.Fab', 'mcpnote', 0.8)
    return s + ')\n'


# --- HW-178 CD74HC4067 module, 40.64 x 17.78 mm --------------------------------------------------------------------
MUX = 'CD74HC4067_HW-178_Module'


def hw178():
    """HW-178 CD74HC4067 breakout. It is a copy of the SparkFun BOB-09056 layout: geometry from SparkFun's Eagle
    board (github.com/sparkfun/Analog_Digital_MUX_Breakout, Hardware/Analog-Digital-Mux-Breakout.brd, CC BY-SA):
    board 0.7 x 1.6 in, channel row and control row 0.6 in (15.24 mm) apart, control row centred, 3.3 mm holes at the
    control-row corners. Checked against a ProtoSupplies photo of the HW-178: same pin order, control row centred with
    GND at the C0 end, holes within 0.2 mm of the SparkFun positions.
    Seen from the component side, channel row on top, left to right C0..C15; control row below, left to right
    GND, VCC, EN, S0, S1, S2, S3, SIG."""
    W, H, P = 40.64, 17.78, 2.54
    items = [('C%d' % i, -19.05 + i * P, -7.62) for i in range(16)]
    items += [(n, -8.89 + i * P, 7.62) for i, n in enumerate(['GND', 'VCC', 'EN', 'S0', 'S1', 'S2', 'S3', 'SIG'])]
    s = head(MUX, 'HW-178 CD74HC4067 module (SparkFun BOB-09056 layout): 1x16 channel row and centred 1x8 control row, 15.24 mm apart.', 'MX', 'CD74HC4067 module')
    s += outline('mux', W, H, [(-17.78, 6.35), (17.78, 6.35)])
    s += pads('mux', items, 1.0, 1.7)
    return s + ')\n'


# --- GY-PCM5102 DAC module, 31.6 x 17.1 mm -------------------------------------------------------------------------
DAC = 'PCM5102_GY-PCM5102_Module'


def pcm5102():
    """Purple GY-PCM5102 I2S DAC module (6-pin I2S header, 9-pin function/output header, H1-H4 straps, onboard
    3.5 mm jack). Geometry from two independent KiCad sources that agree within 0.3 mm: the open-source rebuild
    github.com/Giuseppe499/KiCad-GY-PCM5102A (CERN-OHL-S, used here) and sstojos/zynthian-miniature GY-PCM5102.kicad_mod.
    The two headers are NOT on a common 2.54 mm grid (9-pin row starts 6.46 mm right and 0.84 mm above the 6-pin
    column's top pin). Seen from the component side, 9-pin row along the top edge, left to right:
    FLT, DEMP, XSMT, FMT, A3V3, GND, OUTR, GND, OUTL; 6-pin column along the left edge, top to bottom:
    SCK, BCK, DIN, LCK, GND, VIN. The onboard jack sits at the bottom right and overhangs the edge by 1.5 mm."""
    W, H, P = 31.6, 17.1, 2.54
    top = ['FLT', 'DEMP', 'XSMT', 'FMT', 'A3V3', 'GND', 'OUTR', 'GND', 'OUTL']
    left = ['SCK', 'BCK', 'DIN', 'LCK', 'GND', 'VIN']
    items = [(n, -14.25, -6.41 + i * P) for i, n in enumerate(left)]
    items += [(n, -7.79 + i * P, -7.25) for i, n in enumerate(top)]
    s = head(DAC, 'GY-PCM5102 module 31.6x17.1 mm: 1x6 I2S column (left) + 1x9 function/output row (top), off-grid to each other. From Giuseppe499/KiCad-GY-PCM5102A.', 'DAC', 'PCM5102 module')
    s += outline('dac', W, H)
    s += rect(8.2, -4.0, 12.9, 10.0, 'F.Fab', 0.1, 'dacjack') + rect(8.2, 8.55, 12.9, 10.3, 'F.CrtYd', 0.05, 'dacjackcrt')
    s += pads('dac', items, 1.1, 1.9)
    return s + ')\n'


# --- 6.35 mm main output jack: panel-mounted on the rear panel, wired to two pads ------------------------------------
JACK = 'Jack_6.35mm_PanelWire_TS'


def jack_wire():
    """Two solder pads for the wires of the panel-mounted 6.35 mm main output jack (mono TS: tip = signal,
    sleeve = ground). 1.3 mm holes take up to 0.5 mm2 stranded wire; strain-relieve the pair."""
    s = head(JACK, 'Wire pads for the panel-mounted 6.35 mm mono main output jack: T = tip (signal), S = sleeve (ground).', 'J', '6.35 mm jack (panel, wired)')
    s += rect(-4.6, -2.2, 4.6, 2.2, 'F.CrtYd', 0.05, 'jackcrt')
    s += pad('T', -2.54, 0, 'jackT', d=1.3, s=2.4, shape='rect') + pad('S', 2.54, 0, 'jackS', d=1.3, s=2.4)
    s += text('T', -2.54, -2.9, 'F.SilkS', 'jackTt') + text('S', 2.54, -2.9, 'F.SilkS', 'jackSt')
    return s + ')\n'


FOOTPRINTS = {  # name: (generator, board, refs)
    ESP: (esp32, 'core', ['MCU1']),
    MCP: (mcp23017, 'control', ['IO1', 'IO2', 'IO3']),
    MUX: (hw178, 'control', ['MX1', 'MX2']),
    DAC: (pcm5102, 'core', ['DAC1']),
    JACK: (jack_wire, 'core', ['JMAIN']),
}


def write():
    for name, (gen, board, _) in FOOTPRINTS.items():
        d = ROOT / board / 'libraries/Compact.pretty'
        d.mkdir(parents=True, exist_ok=True)
        (d / (name + '.kicad_mod')).write_text(gen())


def apply(boards=('control', 'core')):
    """Replace the placeholder (or older) footprint of every listed ref, keeping position, rotation, side and 3D
    models, and give each pad the design-master net of the pin with the same number."""
    import json, pcbnew as p
    comps = {c['ref']: c for c in json.load(open(ROOT / 'design-master.json'))['components']}
    for board in boards:
        pcb = ROOT / board / (board + '.kicad_pcb')
        b = p.LoadBoard(str(pcb))
        todo = {r: n for n, (_, bd, refs) in FOOTPRINTS.items() if bd == board for r in refs}

        def net(n):
            ni = b.FindNet(n)
            if ni is None:
                ni = p.NETINFO_ITEM(b, n); b.Add(ni)
            return ni
        for f in list(b.GetFootprints()):
            r = f.GetReference()
            if r not in todo:
                continue
            nets = {q['number']: q['net'] for q in comps[r]['pins']}
            new = p.FootprintLoad(str(ROOT / board / 'libraries/Compact.pretty'), todo[r])
            new.SetReference(r); new.SetValue(comps[r]['value']); new.Reference().SetVisible(False); new.Value().SetVisible(False)
            for m in f.Models():
                new.Add3DModel(m)
            pos = f.GetPosition()
            b.Add(new)                            # Flip() crashes on a footprint that is not on a board yet
            new.SetPosition(pos)
            if f.IsFlipped():
                new.Flip(pos, p.FLIP_DIRECTION_LEFT_RIGHT)
            new.SetOrientation(f.GetOrientation())
            for pd in new.Pads():
                n = nets.get(pd.GetNumber())
                if n:
                    pd.SetNet(net(n))
            b.Remove(f)
        p.SaveBoard(str(pcb), b)


if __name__ == '__main__':
    if '--apply-one' in sys.argv:          # pcbnew cannot reliably load a second board in one process
        apply((sys.argv[sys.argv.index('--apply-one') + 1],))
        sys.exit(0)
    write()
    if '--apply' in sys.argv:
        import subprocess
        for board in ('control', 'core'):
            subprocess.run([sys.executable, __file__, '--apply-one', board], check=True)
