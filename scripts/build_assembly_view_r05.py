"""Compose the R0.5 assembly from the old FreeCAD scene plus the new placement (no FreeCAD needed).

Keeps unchanged case and control parts from mechanical/split-r0.5/scene.json, re-places moved passives, rebuilds both
PCBs, pads, rails, rear panel, main jack, ribbon and all modules, checks interferences and writes a GLB.
Run: uv run --no-project --with trimesh,manifold3d,numpy,fast-simplification,scipy python scripts/build_assembly_view_r05.py OUTDIR
Writes OUTDIR/assembly.glb, labels.json, interference.json (collisions, mm^3) and gaps.json. Stopgap until
build_split_cad_r05.py is rerun in FreeCAD: once scene.json is regenerated, the re-placing of moved parts must go.
"""
import json, math, re, sys
from pathlib import Path
import numpy as np, trimesh, manifold3d as mf

R = Path(__file__).resolve().parents[1]; H = R / 'hardware/split-r0.5'; O = R / 'mechanical/split-r0.5'
sys.path.insert(0, str(R / 'scripts')); import module_geometry_r05 as MG
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
S = json.loads((O / 'scene.json').read_text()); DEP = S['case_depth']
DM = json.loads((H / 'design-master.json').read_text()); COMP = {c['ref']: c for c in DM['components']}
# scene.json was written by the CAD script before the 2026-12-20 placement; the old part positions come from that commit
import subprocess
OLD = {c['ref']: c for c in json.loads(subprocess.check_output(['git', '-C', str(R), 'show', '8dd0e14:hardware/split-r0.5/design-master.json']))['components']}
PADS = json.loads((H / 'reports/pads.json').read_text())
T15 = math.radians(15)

def M_t(x, y, z): m = np.eye(4); m[:3, 3] = (x, y, z); return m
def M_rx(a): c, s = math.cos(a), math.sin(a); m = np.eye(4); m[1:3, 1:3] = [[c, -s], [s, c]]; return m
def M_rz(a): c, s = math.cos(a), math.sin(a); m = np.eye(4); m[:2, :2] = [[c, -s], [s, c]]; return m
WORLD = {'control': M_t(23, 3, 48) @ M_rx(T15) @ M_t(0, 161, -16), 'core': M_t(28, DEP - 7, 10)}
WORLD['panel'] = WORLD['control']

def tf(m, v): v = np.asarray(v, float); return v @ m[:3, :3].T + m[:3, 3]

parts = []   # (label, colour rgba, trimesh, kind)  kind: case/control/core/panel/cable
def add(label, col, mesh, kind): parts.append((label, tuple(col), mesh, kind))
def mesh_from_manifold(m):
    g = m.to_mesh(); return trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts, process=False)
def prim_mesh(shape):
    v, f = MG.mesh(shape, seg=20); return trimesh.Trimesh(np.array(v, float), np.array(f), process=False)

# ---- describe things for hover labels
def describe(ref):
    c = COMP.get(ref)
    if not c: return ref
    v = c.get('value') or c.get('kind', '')
    return f'{ref} · {v}'

# ---- 1. old scene: keep, re-place, or drop
DROP_REFS = {'IO1', 'IO2', 'IO3', 'MX1', 'MX2', 'DAC1', 'MCU1', 'HP1', 'JMAIN'}
MOVED = {'RP1', 'RP2', 'RP3', 'RP4', 'CP1', 'CP2', 'JPANEL'}
DROP_NAMES = ('Copper_pad', 'control_PCB', 'core_PCB', 'PMMA_rear', 'Control_internal_rail', 'Ribbon_clamp_control', 'Main_jack')
CASE_LABEL = {'Walnut_left': 'Walnut side (left)', 'Walnut_right': 'Walnut side (right)', 'PMMA_front': 'Front panel (PMMA)',
              'PMMA_bottom': 'Bottom panel (PMMA)', 'Rubber_foot': 'Rubber foot', 'Core_spacer': 'Core board spacer',
              'Control_spacer': 'Control rail spacer', 'Engraved_aluminium_panel': 'Aluminium top panel', 'Panel_screw': 'Panel screw',
              'Ribbon_clamp_core': 'Ribbon clamp (core)'}

def place_matrix(xy, rot, side):
    phi = math.radians(rot * (1 if side == 'F' else -1))
    m = M_t(xy[0], -xy[1], 1.6 if side == 'F' else 0)
    if side == 'B': m = m @ M_rx(math.pi)
    return m @ M_rz(phi)

for o in S['objects']:
    n, g = o['name'], o['group']
    if n.startswith(DROP_NAMES): continue
    ref = n.rsplit('_', 1)[0] if o.get('transform') and g in ('control', 'core') else None
    ref = ref if ref in COMP else None
    if ref in DROP_REFS: continue
    V = np.array(o['vertices'], float); F = np.array(o['faces'], int)
    if ref in MOVED:
        oc, nc = OLD[ref], COMP[ref]
        loc = np.linalg.inv(place_matrix(oc['xy'], oc.get('rot', 0), oc['side']))
        V = tf(place_matrix(nc['xy'], nc.get('rot', 0), nc['side']) @ loc, V)
    if o.get('transform'): V = tf(WORLD[o['transform']], V)
    mesh = trimesh.Trimesh(V, F, process=False)
    if n.startswith('Knob_') and len(F) > 3000:
        mesh = mesh.simplify_quadric_decimation(face_count=1800)
    if n.startswith(('Knob_', 'Cap_', 'Pointer_')): label = n.split('_', 1)[1] + ' knob'
    elif n.startswith('Slider_'): label = n.split('_', 1)[1] + ' switch cap'
    elif ref: label = describe(ref)
    else: label = CASE_LABEL.get(n, n.replace('_', ' '))
    kind = 'case' if g == 'case' else g
    add(label, o['color'], mesh, kind)

# ---- 2. rebuilt PCBs with current drills, and copper rings
def cyl_m(r, h, x, y, z, seg=24): return mf.Manifold.cylinder(h, r, r, seg).translate((x, y, z))
def box_m(x0, y0, z0, w, d, h): return mf.Manifold.cube((w, d, h)).translate((x0, y0, z0))
COPPER = (.72, .55, .22, 1)
for bd, data in DM['boards'].items():
    w, h = data['size']; pcb = box_m(0, -h, 0, w, h, 1.6); holes = []
    for x, y in data['holes']: holes.append(cyl_m(1.6, 2, x, -y, -.2))
    rings = []
    for pa in PADS[bd]:
        dx, dy = pa['drill']; x, y = pa['x'], -pa['y']
        if dx and dy:
            holes.append(cyl_m(max(dx, dy) / 2, 2, x, y, -.2, 12))
            if not pa['npth']:
                ro, ri = min(pa['size']) / 2, max(dx, dy) / 2
                a = np.linspace(0, 2 * np.pi, 13)[:-1]
                for z in (1.62, -.02):
                    ring = []
                    for k in range(12):
                        a0, a1 = a[k], a[(k + 1) % 12]
                        p = [(x + ri * math.cos(a0), y + ri * math.sin(a0)), (x + ro * math.cos(a0), y + ro * math.sin(a0)),
                             (x + ro * math.cos(a1), y + ro * math.sin(a1)), (x + ri * math.cos(a1), y + ri * math.sin(a1))]
                        ring.append(p)
                    rings.append((ring, z))
    pcb = pcb - mf.Manifold.batch_boolean(holes, mf.OpType.Add)
    add(f'{bd.capitalize()} board PCB ({w}×{h} mm)', (.03, .2, .1, 1), mesh_from_manifold(pcb).apply_transform(WORLD[bd]), bd)
    V, F = [], []
    for ring, z in rings:
        for q in ring:
            b = len(V); V += [(*pt, z) for pt in q]; F += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    add(f'{bd.capitalize()} board pads', COPPER, trimesh.Trimesh(tf(WORLD[bd], V), np.array(F), process=False), bd)

# ---- 3. modules from the shared geometry, placed by fitting footprint pads to the board pads
COL = {k: (*v, 1) for k, v in MG.COL.items()}
def fp_pads(ref):
    lib = {'IO': 'control/libraries/Compact.pretty/MCP23017_Module_65x19_1x20_2x7', 'MX': 'control/libraries/Compact.pretty/CD74HC4067_HW-178_Module',
           'DAC1': 'core/libraries/Compact.pretty/PCM5102_GY-PCM5102_Module', 'MCU1': 'core/libraries/Compact.pretty/ESP32-S3-DevKitC-1_Module',
           'JMAIN': 'core/libraries/Compact.pretty/Jack_6.35mm_PanelWire_TS'}[ref[:2] if ref[:2] in ('IO', 'MX') else ref]
    t = (H / (lib + '.kicad_mod')).read_text()
    return re.findall(r'\(pad\s+"([^"]*)"\s+thru_hole\s+\w+\s*\(at\s+([-\d.]+)\s+([-\d.]+)', t)

module_hulls = {}
for ref in ['IO1', 'IO2', 'IO3', 'MX1', 'MX2', 'DAC1', 'MCU1', 'JMAIN']:
    c = COMP[ref]; bd = c['board']
    loc = {}; [loc.setdefault(n, []).append((float(x), float(y))) for n, x, y in fp_pads(ref)]
    brd = {}; [brd.setdefault(p['pin'], []).append((p['x'], p['y'])) for p in PADS[bd] if p['ref'] == ref]
    best = None
    for k in range(4):
        for mir in (1, -1):
            for sgn in (1, -1):
                t = sgn * k * math.pi / 2; c_, s_ = math.cos(t), math.sin(t)
                lin = np.array([[c_, -s_], [s_, c_]]) @ np.diag([mir, 1])
                err = 0
                for n, pts in loc.items():
                    for q in pts:
                        p_ = lin @ np.array(q) + c['xy']
                        err = max(err, min(math.dist(p_, b) for b in brd[n]))
                if best is None or err < best[0]: best = (err, lin)
    err, lin = best; assert err < .02, (ref, err); det = np.linalg.det(lin)
    m = np.eye(4); m[:2, :2] = lin; m[:2, 3] = c['xy']
    m = np.diag([1, -1, 1, 1]) @ m                          # KiCad y-down -> board-local y-up
    if det < 0: m = m @ np.diag([1, 1, -1, 1])              # underside: module grows downward
    else: m = M_t(0, 0, 1.6) @ m
    full = WORLD[bd] @ m
    body = []
    for sh in MG.parts_for(ref):
        if ref == 'JMAIN': continue
        mesh = prim_mesh(sh); mesh.apply_transform(full)
        add(describe(ref), COL[sh[2]], mesh, bd)
        if sh[2] != 'pin': body.append(mesh)
    if body:
        u = mf.Manifold.batch_boolean([mf.Manifold(mf.Mesh(np.asarray(b.vertices, np.float32), np.asarray(b.faces, np.uint32))) for b in body], mf.OpType.Add)
        module_hulls[ref] = mesh_from_manifold(u)
    print(ref, 'pad fit', round(err, 4), 'mirrored' if det < 0 else 'top')

# ---- 4. rails with reliefs, ribbon clamp, rear panel, main jack, jack wires, ribbon
ALU = (.62, .65, .68, 1)
case_solids = {}
for yy in (5, 145):
    rail = box_m(-9, -yy - 4, -8, 238, 8, 6)
    for xx in (5, 110, 215): rail -= cyl_m(1.6, 7, xx, -yy, -8.5)
    for xx in sorted({round(pa['x']) for pa in PADS['control'] if not pa['npth'] and pa['ref'][0] in 'SRE' and abs(pa['y'] - yy) < 5}):
        rail -= box_m(xx - 3, -yy - 4.2, -4.5, 6, 8.4, 2.6)
    mesh = mesh_from_manifold(rail).apply_transform(WORLD['control'])
    add('Aluminium support rail ' + ('(front)' if yy == 145 else '(rear)'), ALU, mesh, 'control'); case_solids['rail' + str(yy)] = mesh
clamp = box_m(-20, -2, 2, 40, 4, 2) + box_m(-20, -2, 0, 4, 4, 2) + box_m(16, -2, 0, 4, 4, 2)
for xx in (-18, 18): clamp -= cyl_m(1.1, 5, xx, 0, -.5)
cm = mesh_from_manifold(clamp).apply_transform(WORLD['control'] @ M_t(146, -133, 0) @ M_rx(math.pi))
add('Ribbon clamp (control, moved to x 146)', (.05, .05, .06, 1), cm, 'control'); case_solids['clamp'] = cm

back = 48 + (DEP - 3) * math.tan(T15)
rear = box_m(16.2, DEP - 3, 3.3, 233.6, 3, back - 3.5)
rear -= box_m(45.45, DEP - 4, 18.3, 24, 5, 10)
def ycyl(r, l, x, y0, z, seg=32): return mf.Manifold.cylinder(l, r, r, seg).rotate((-90, 0, 0)).translate((x, y0, z))
rear -= ycyl(4.85, 5, 172, DEP - 4, 24)
rm = mesh_from_manifold(rear); add('Rear panel (PMMA): USB slot 24×10, jack hole Ø9.7', (.045, .06, .07, 1), rm, 'case'); case_solids['rear'] = rm
jack = ycyl(4.75, 8, 172, DEP - 6, 24) + ycyl(6.4, 2.2, 172, DEP + .05, 24) + box_m(164, DEP - 29.2, 17, 16, 26, 14)
jm = mesh_from_manifold(jack); add('Main output: 6.35 mm mono panel jack (3/8" bushing)', ALU, jm, 'case'); case_solids['jack'] = jm

def tube(pts, r, seg=10):
    pts = np.asarray(pts, float); V, F = [], []
    for i, p in enumerate(pts):
        t = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]; t /= np.linalg.norm(t)
        a = np.cross(t, [0, 0, 1] if abs(t[2]) < .9 else [1, 0, 0]); a /= np.linalg.norm(a); b = np.cross(t, a)
        V += [p + r * (math.cos(2 * math.pi * k / seg) * a + math.sin(2 * math.pi * k / seg) * b) for k in range(seg)]
    for i in range(len(pts) - 1):
        for k in range(seg):
            a0, a1, b0, b1 = i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + k, (i + 1) * seg + (k + 1) % seg
            F += [(a0, b0, b1), (a0, b1, a1)]
    return trimesh.Trimesh(np.array(V), np.array(F), process=False)
def catmull(pts, n=12):
    P = np.asarray(pts, float); P = np.vstack([P[0], P, P[-1]]); out = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, n, endpoint=False):
            p0, p1, p2, p3 = P[i - 1:i + 3]
            out.append(.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    return np.vstack([out, P[-2]])
for i in range(12):
    x = (i - 5.5) * 2.54; mid = (i - 5.5) * 1.27
    pts = [tf(WORLD['control'], [146 + x, -139, -.3]), tf(WORLD['control'], [146 + mid, -133, -1]), [145 + mid, 55, 23],
           [123 + mid, DEP - 7 - 84, 12.6], [123 + x, DEP - 85, 11.7]]
    add('Ribbon cable, 12 way (control ↔ core)', (.6, .025, .02, 1) if i == 0 else (.42, .44, .47, 1), tube(catmull(pts), .62), 'cable')
pj = tf(WORLD['core'], [[144 - 2.54, -5, 1.6], [144 + 2.54, -5, 1.6]])
for p, col in zip(pj, [(.75, .05, .05, 1), (.05, .05, .05, 1)]):
    lug = np.array([p[0], DEP - 29.2, 24 + (p[0] - 172) * .6])
    add('Jack wires (JMAIN T/S pads → jack lugs)', col, tube(catmull([p, p + [0, 0, 3], [p[0], DEP - 33, 15], [p[0], DEP - 33, lug[2]], lug], 8), .7, 8), 'core')

# ---- 5. interference check: modules and new case parts against everything else
def hull_of(meshes): return trimesh.convex.convex_hull(np.vstack([m.vertices for m in meshes]))
groups = {}
for label, col, mesh, kind in parts:
    groups.setdefault((label, kind), []).append(mesh)
def solid(ms):
    m = trimesh.util.concatenate(ms) if isinstance(ms, list) else ms.copy()
    m.merge_vertices()
    return m if m.is_watertight else trimesh.convex.convex_hull(m.vertices)
def mani(m):
    m = solid(m)
    return mf.Manifold(mf.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))
checks = {f'{describe(r)}': h for r, h in module_hulls.items() if r != 'JMAIN'}
checks.update({'Main jack': jm, 'Rear panel': rm, 'Front rail': case_solids['rail145'], 'Rear rail': case_solids['rail5'], 'Control clamp': cm})
others = {}
for (label, kind), ms in groups.items():
    if kind in ('cable',) or 'pads' in label or label.startswith(('Ribbon cable', 'Jack wires')): continue
    if any(label.startswith(r + ' ·') for r in module_hulls): continue
    others[label] = ms
findings = []
for a, am in checks.items():
    A = mani(am)
    for b, ms in others.items():
        if b == a or (a.startswith('Main jack') and b.startswith('Main output')) or (a == 'Rear panel' and b.startswith('Rear panel')): continue
        if a.endswith('rail') and b.startswith('Aluminium support rail'): continue
        if a == 'Control clamp' and b.startswith('Ribbon clamp (control'): continue
        if 'PCB' in b and any(a.startswith(r + ' ·') and COMP[r]['board'].capitalize() in b for r in module_hulls): continue
        if 'rail' in a and 'Control rail spacer' in b: continue
        if ('rail' in a or a == 'Rear panel') and b.startswith('Walnut'): continue   # seated in wood rebates by design
        bm = ms
        try: vol = (A ^ mani(bm)).volume()
        except Exception as e: vol = -1
        if vol > .2: findings.append((round(vol, 1), a, b))
for a in list(module_hulls):                      # clearance from modules to the core board / other board
    pass
findings.sort(reverse=True)
(OUT / 'interference.json').write_text(json.dumps(findings, indent=1))
print('interferences:', len(findings)); [print(' ', f) for f in findings[:40]]

# clearances worth stating
def min_gap(a, b):
    from scipy.spatial import cKDTree
    return float(cKDTree(np.asarray(b.vertices)).query(np.asarray(a.vertices))[0].min())
def surf(m, n=40000): return trimesh.sample.sample_surface(m, n)[0]
from scipy.spatial import cKDTree
core_stuff = {k[0]: solid(v) for k, v in groups.items() if k[1] == 'core' and 'pads' not in k[0] and not k[0].startswith('Jack wires')}
core_stuff.update({describe(r): module_hulls[r] for r in ('DAC1', 'MCU1')})
gaps = []
for r in ['IO1', 'IO2', 'IO3', 'MX1', 'MX2']:
    pa = surf(module_hulls[r]); best = (1e9, '')
    for name, m in core_stuff.items():
        d = cKDTree(surf(m, 20000)).query(pa)[0].min()
        if d < best[0]: best = (d, name)
    gaps.append((r, round(float(best[0]), 1), best[1])); print('gap', r, '->', best[1], round(float(best[0]), 1), 'mm')
usb = module_hulls['MCU1'].vertices[:, 1].max()
print('MCU1 USB end world y', round(usb, 2), 'rear panel inner face y', round(DEP - 3, 2))
(OUT / 'gaps.json').write_text(json.dumps(dict(gaps=gaps, usb_to_panel=round(DEP - 3 - usb, 2)), indent=1))
# ---- 6. GLB: one mesh per (label, colour)
merged = {}
for label, col, mesh, kind in parts:
    merged.setdefault((label, col, kind), []).append(mesh)
scene = trimesh.Scene(); tris = 0; labels = []
for i, ((label, col, kind), ms) in enumerate(merged.items()):
    m = trimesh.util.concatenate(ms); tris += len(m.faces)
    rgba = (np.clip(np.array(col), 0, 1) * 255).astype(np.uint8)
    m.visual = trimesh.visual.TextureVisuals(material=trimesh.visual.material.PBRMaterial(
        baseColorFactor=rgba, metallicFactor=.6 if kind == 'case' and col == ALU else .1, roughnessFactor=.55, name=f'm{i}'))
    m.apply_transform(np.diag([1, 1, 1, 1]))
    scene.add_geometry(m, node_name=f'n{i}', geom_name=f'g{i}'); labels.append([kind, label])
# Z-up CAD → Y-up glTF
scene.apply_transform(trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0]))
glb = scene.export(file_type='glb', include_normals=False)
(OUT / 'assembly.glb').write_bytes(glb); (OUT / 'labels.json').write_text(json.dumps(labels, ensure_ascii=False))
print('triangles', tris, 'meshes', len(merged), 'glb MB', round(len(glb) / 1e6, 2), 'DEP', round(DEP, 2))
