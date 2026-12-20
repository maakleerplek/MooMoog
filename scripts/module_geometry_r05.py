#!/usr/bin/env python3
"""Simple 3D geometry of the purchased modules (R0.5), matching the generated footprints pad for pad.

Used for the KiCad 3D models (``--wrl``: writes hardware/split-r0.5/<board>/models/<REF>.wrl, no FreeCAD needed) and by
build_assembly_view_r05.py. Shapes are in footprint-local KiCad coordinates: x right, y down, z up from the carrier
surface the module is mounted on, millimetres. Every module stands on 8.5 mm female header sockets.
Geometry other than pins, sockets and board outline (chips, jacks, shields) is indicative only.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'hardware/split-r0.5'
SOCKET = 8.5          # female header height
PCB = 1.6
COL = {'socket': (.03, .03, .035), 'pin': (.80, .62, .20), 'chip': (.04, .04, .05), 'metal': (.72, .74, .76),
       'green': (.03, .30, .12), 'blue': (.05, .18, .55), 'purple': (.30, .10, .42), 'black': (.06, .06, .07),
       'smd': (.55, .40, .20), 'red': (.70, .06, .04), 'wire_red': (.75, .05, .05), 'wire_black': (.05, .05, .05)}


def box(x0, y0, z0, x1, y1, z1, col):
    return ('box', (min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1)), col)


def cyl(cx, cy, z0, r, h, col, axis='z'):
    return ('cyl', (cx, cy, z0, r, h, axis), col)


def header_row(points, parts, rows_wide=1):
    """Female socket strip under a straight row of pins (points sorted along the row) plus the male pins."""
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    horiz = (max(xs) - min(xs)) >= (max(ys) - min(ys))
    w = 2.5 * rows_wide
    if horiz:
        cy = sum(ys) / len(ys)
        parts.append(box(min(xs) - 1.27, cy - w / 2, 0, max(xs) + 1.27, cy + w / 2, SOCKET, 'socket'))
    else:
        cx = sum(xs) / len(xs)
        parts.append(box(cx - w / 2, min(ys) - 1.27, 0, cx + w / 2, max(ys) + 1.27, SOCKET, 'socket'))
    for x, y in points:
        parts.append(box(x - .32, y - .32, -3.0, x + .32, y + .32, SOCKET + PCB + 2.4, 'pin'))


def board(parts, w, h, col, cx=0, cy=0):
    parts.append(box(cx - w / 2, cy - h / 2, SOCKET, cx + w / 2, cy + h / 2, SOCKET + PCB, col))


def chip(parts, x, y, w, h, t=1.2):
    z = SOCKET + PCB
    parts.append(box(x - w / 2, y - h / 2, z, x + w / 2, y + h / 2, z + t, 'chip'))


def smd(parts, x, y, w=1.6, h=.8):
    z = SOCKET + PCB
    parts.append(box(x - w / 2, y - h / 2, z, x + w / 2, y + h / 2, z + .6, 'smd'))


def mcp23017():
    p = []
    board(p, 65.3, 19.4, 'green')
    header_row([(-30.42 + i * 2.54, 7.62) for i in range(20)], p)
    header_row([(26.73, 7.62 - k * 2.54) for k in range(7)] + [(29.27, 7.62 - k * 2.54) for k in range(7)], p, 2)
    for i, (x, y) in enumerate([(-27.78, -3.33), (15.94, -3.33)]):          # M3 holes as metal rings
        p.append(cyl(x, y, SOCKET + PCB, 2.2, .05, 'metal'))
    chip(p, -5, -2.5, 10.2, 5.3)
    for i in range(3):
        smd(p, -24 + i * 2.6, -2)
    for i in range(4):
        smd(p, 5 + i * 2.6, -6, 1.6, .8)
    return p


def hw178():
    p = []
    board(p, 40.64, 17.78, 'blue')
    header_row([(-19.05 + i * 2.54, -7.62) for i in range(16)], p)
    header_row([(-8.89 + i * 2.54, 7.62) for i in range(8)], p)
    for x, y in [(-17.78, 6.35), (17.78, 6.35)]:
        p.append(cyl(x, y, SOCKET + PCB, 2.2, .05, 'metal'))
    chip(p, 0, 0, 7.8, 4.4)
    smd(p, 12, 2)
    return p


def pcm5102():
    p = []
    board(p, 31.6, 17.1, 'purple')
    header_row([(-14.25, -6.41 + i * 2.54) for i in range(6)], p)
    header_row([(-7.79 + i * 2.54, -7.25) for i in range(9)], p)
    chip(p, -2, 1, 6.5, 4.4)
    for i in range(6):
        smd(p, -9 + (i % 3) * 3, 4 + (i // 3) * 2.5)
    z = SOCKET + PCB                                                           # onboard 3.5 mm jack, unused
    p.append(box(8.2, -4, z, 12.9, 8.5, z + 5, 'black'))
    p.append(cyl(10.55, 8.5, z + 2.5, 3, 1.5, 'black', axis='y'))
    return p


def esp32():
    p = []
    L = 62.74
    board(p, 25.4, L, 'black')
    header_row([(-11.43, -30.1 + i * 2.54) for i in range(22)], p)
    header_row([(11.43, -30.1 + i * 2.54) for i in range(22)], p)
    z = SOCKET + PCB
    p.append(box(-9, -L / 2, z, 9, -L / 2 + 25.5, z + .8, 'blue'))           # WROOM module carrier
    p.append(box(-8.5, -L / 2 + 6.5, z + .8, 8.5, -L / 2 + 24.5, z + 3.2, 'metal'))   # shield can
    for cx in (-4.5, 5.6):                                                      # two USB-C receptacles at the rear end
        p.append(box(cx - 4.47, L / 2 - 7.35, z, cx + 4.47, L / 2 + .5, z + 3.2, 'metal'))
    chip(p, 0, 12, 4, 4)
    for i in range(6):
        smd(p, -7 + (i % 3) * 4, 4 + (i // 3) * 3)
    return p


def jack_wires():
    return [cyl(-2.54, 0, 0, .8, 12, 'wire_red'), cyl(2.54, 0, 0, .8, 12, 'wire_black')]


MODELS = {'IO': mcp23017, 'MX': hw178, 'DAC1': pcm5102, 'MCU1': esp32, 'JMAIN': jack_wires}
BOARD_OF = {'IO': 'control', 'MX': 'control', 'DAC1': 'core', 'MCU1': 'core', 'JMAIN': 'core'}
REFS = {'control': ['IO1', 'IO2', 'IO3', 'MX1', 'MX2'], 'core': ['DAC1', 'MCU1', 'JMAIN']}


def parts_for(ref):
    key = ref[:2] if ref[:2] in ('IO', 'MX') else ref
    return MODELS[key]()


def mesh(shape, seg=16):
    """Triangle mesh of one shape: (vertices, faces) in footprint-local coordinates."""
    kind, a, _ = shape
    if kind == 'box':
        x0, y0, z0, x1, y1, z1 = a
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
        return v, f
    cx, cy, z0, r, h, axis = a
    v = []
    for k in range(seg):
        t = 2 * math.pi * k / seg
        u, w = r * math.cos(t), r * math.sin(t)
        if axis == 'z':
            v += [(cx + u, cy + w, z0), (cx + u, cy + w, z0 + h)]
        else:                                    # along +y from (cx, cy), centre height z0
            v += [(cx + u, cy, z0 + w), (cx + u, cy + h, z0 + w)]
    b, t_ = len(v), len(v) + 1
    if axis == 'z':
        v += [(cx, cy, z0), (cx, cy, z0 + h)]
    else:
        v += [(cx, cy, z0), (cx, cy + h, z0)]
    f = []
    for k in range(seg):
        a0, a1, b0, b1 = 2 * k, 2 * k + 1, 2 * ((k + 1) % seg), 2 * ((k + 1) % seg) + 1
        f += [(a0, b0, b1), (a0, b1, a1), (b, b0, a0), (t_, a1, b1)]
    return v, f


def wrl(parts):
    """VRML 2 text for KiCad: 1 unit = 2.54 mm, y up (footprint y is down)."""
    out = ['#VRML V2.0 utf8']
    by_col = {}
    for sh in parts:
        by_col.setdefault(sh[2], []).append(sh)
    for col, shapes in by_col.items():
        V, F = [], []
        for sh in shapes:
            v, f = mesh(sh)
            o = len(V)
            V += v
            F += [(a + o, b + o, c + o) for a, b, c in f]
        pts = ', '.join(f'{x / 2.54:.5f} {-y / 2.54:.5f} {z / 2.54:.5f}' for x, y, z in V)
        idx = ', '.join(f'{a} {c} {b} -1' for a, b, c in F)          # y mirrored: flip winding
        r, g, b = COL[col]
        out.append(f'Shape {{ appearance Appearance {{ material Material {{ diffuseColor {r} {g} {b} specularColor .2 .2 .2 shininess .3 }} }} '
                   f'geometry IndexedFaceSet {{ solid FALSE coord Coordinate {{ point [ {pts} ] }} coordIndex [ {idx} ] }} }}')
    return '\n'.join(out) + '\n'


def write_wrl():
    for board, refs in REFS.items():
        for ref in refs:
            (ROOT / board / 'models' / f'{ref}.wrl').write_text(wrl(parts_for(ref)))


def link_models():
    """Make sure every module footprint points at its model (the ESP32 footprint had none)."""
    import pcbnew as p
    board = sys.argv[sys.argv.index('--link') + 1]
    pcb = ROOT / board / (board + '.kicad_pcb')
    b = p.LoadBoard(str(pcb))
    for f in b.GetFootprints():
        if f.GetReference() in REFS[board]:
            f.Models().clear()
            m = p.FP_3DMODEL(); m.m_Filename = '${KIPRJMOD}/models/' + f.GetReference() + '.wrl'
            f.Add3DModel(m)
    p.SaveBoard(str(pcb), b)


if __name__ == '__main__':
    if '--link' in sys.argv:
        link_models()
    if '--wrl' in sys.argv:
        write_wrl()
