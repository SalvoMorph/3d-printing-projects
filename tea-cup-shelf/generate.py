"""
Tea cup shelf - parametric model (default cabinet: 300 x 240 x 330 mm inside).

Two mirrored modules (left/right) placed side by side and joined in the middle with 4 M4x25 bolts + nuts:
  - perforated top (Voronoi or honeycomb) with a solid border and a front apron,
  - perforated outer side and back wall (holes closed at 45 degrees: they print without supports).
Printing: module UPSIDE DOWN (top on the bed) -> no supports, smooth cup-resting face.

Examples:
  python generate.py                                  # Voronoi, default dimensions -> STL + preview
  python generate.py honeycomb --gcode                # honeycomb, STL + PETG G-code at 0.24 mm
  python generate.py --cabinet 320 240 330 --clearance 130 --gcode
  python generate.py --seed 3 --cell 22 --gcode --layer 0.28
  python generate.py -h                               # all options

Outputs: module_left[_honeycomb].stl, module_right[_honeycomb].stl, preview[_honeycomb].png
         (+ *_<layer>mm_PETG.gcode with --gcode)
Requires: pip install manifold3d trimesh matplotlib numpy  (and PrusaSlicer for --gcode)
"""
import math
import os
import sys

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

OUT = os.path.dirname(os.path.abspath(__file__))


def _args(patterns, default_pattern, d):
    import argparse
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("pattern", nargs="?", default=default_pattern, choices=patterns,
                   help=f"hole pattern (default: {default_pattern})")
    p.add_argument("--cabinet", nargs=3, type=float, metavar=("W", "D", "H"), default=d["cabinet"],
                   help=f"cabinet interior in mm (default: {' '.join(str(int(v)) for v in d['cabinet'])})")
    p.add_argument("--gap", type=float, default=d["gap"], help=f"gap per side between shelf and cabinet, mm (default: {d['gap']})")
    p.add_argument("--depth", type=float, default=d["depth"], help=f"shelf depth, mm, max 205 (default: {d['depth']})")
    p.add_argument("--clearance", type=float, default=d["clearance"], help=f"free height under the top, mm (default: {d['clearance']})")
    p.add_argument("--top-thickness", type=float, default=d["pt"], help=f"top thickness, mm (default: {d['pt']})")
    p.add_argument("--wall-thickness", type=float, default=d["t"], help=f"side and back wall thickness, mm (default: {d['t']})")
    p.add_argument("--cell", type=float, default=None, help="average size of the top's Voronoi cells/holes, mm (default: 25)")
    p.add_argument("--seed", type=int, default=7, help="random design number for the Voronoi pattern (default: 7)")
    p.add_argument("--gcode", action="store_true", help="also generate the G-code with PrusaSlicer")
    p.add_argument("--layer", type=float, default=0.24, help="layer height for the G-code (default: 0.24)")
    p.add_argument("--no-preview", action="store_true", help="skip the PNG rendering (faster)")
    p.add_argument("--prusaslicer", default=r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe",
                   help="path to prusa-slicer-console.exe")
    p.add_argument("--printer-preset", default="Anycubic i3 Mega S - PLA ROSSO",
                   help="PrusaSlicer printer preset name (file in %%APPDATA%%\\PrusaSlicer\\printer)")
    p.add_argument("--filament-preset", default="PETG BIANCO TAZZE @MEGA",
                   help="PrusaSlicer filament preset name (file in %%APPDATA%%\\PrusaSlicer\\filament)")
    return p.parse_args()


ARGS = _args(["voronoi", "honeycomb"], "voronoi",
             {"cabinet": [300.0, 240.0, 330.0], "gap": 4.0, "depth": 200.0, "clearance": 126.0, "pt": 6.0, "t": 4.0})

# ----------------------------------------------------------------- PARAMETERS (mm)
CAB_W, CAB_D, CAB_H = ARGS.cabinet   # cabinet interior
CUPS = {"large": (95.0, 130.0), "small": (80.0, 120.0)}   # diameter, width including handle
CUP_H = 100.0

W = (CAB_W - 2 * ARGS.gap) / 2   # width of one module (300 - 2x4 = 292 -> 146)
D = ARGS.depth   # depth (bed is 210)
H_LEG = ARGS.clearance   # height under the top
PT = ARGS.top_thickness   # top thickness
T = ARGS.wall_thickness   # side and back wall thickness
APRON = 14.0       # front apron under the top (stiffens the free edge) -> 112 mm clearance at the front
APRON_T = 6.0
GUSSET = 8.0       # 45-degree fillet between top and walls

HEX_AF = 20.0      # hexagon: distance across flats
RIB = 3.0          # rib between holes
BORDER = 11.0      # solid border of the top
WALL_FRAME = 12.0  # solid border of side/back walls
FOOT = 16.0        # solid strip at the base of the walls
WALL_HEX = True    # pattern on side and back walls too (False = solid walls)

# pattern: "voronoi" (organic cells, default) or "honeycomb" (hexagons). E.g.: python generate.py honeycomb
PATTERN = ARGS.pattern
CELL = ARGS.cell or 25.0       # voronoi: average distance between cell centres (top)
CELL_WALL = CELL * 0.88        # same, for the walls
RIB_WALL = 3.0                 # voronoi: rib width on the walls (the top uses RIB)
ROUND = 3.0                    # voronoi: cell corner radius
SEED = ARGS.seed               # voronoi: change the number for a different design
SUFFIX = "" if PATTERN == "voronoi" else "_" + PATTERN

# centre joint: 4 M4x25 bolts + nuts (head in the left module, nut recessed in the right one)
LUG = 12.0         # thickness of each lug (per module)
BOLT_D, NUT_AF, NUT_H = 4.4, 7.4, 4.0
BOLTS = [  # (y, z, lug extent in y, lug z0, lug z1)
    (12.0, H_LEG - 7, (0.0, 24.0), H_LEG - APRON, H_LEG),
    (D / 2, H_LEG - 7, (D / 2 - 12, D / 2 + 12), H_LEG - APRON, H_LEG),
    (D - T - 12, H_LEG - 7, (D - T - 24, D - T), H_LEG - APRON, H_LEG),
    (D - T - 12, 10.0, (D - T - 24, D - T), 0.0, 20.0),
]

H = H_LEG + PT

_err = []
if W > 205 or D > 205:
    _err.append(f"the {W:.0f} x {D:.0f} mm module does not fit on the 210 x 210 bed (max 205)")
if H > 205:
    _err.append(f"the module is {H:.0f} mm tall: the maximum print height is 205")
if D > CAB_D:
    _err.append(f"depth {D:.0f} is larger than the cabinet ({CAB_D:.0f})")
if H >= CAB_H:
    _err.append(f"the shelf ({H:.0f} mm) is taller than the cabinet ({CAB_H:.0f})")
if _err:
    sys.exit("ERROR: " + "; ".join(_err))


# ----------------------------------------------------------------- HELPERS
def hexagon(af, flat_top):
    r = af / math.sqrt(3)
    a0 = 0 if flat_top else 30
    return [(r * math.cos(math.radians(a0 + 60 * k)), r * math.sin(math.radians(a0 + 60 * k))) for k in range(6)]


def hex_holes(u0, u1, v0, v1, flat_top):
    """Hexagons fully contained in the rectangle [u0,u1]x[v0,v1], on a centred grid."""
    s = HEX_AF + RIB
    r = HEX_AF / math.sqrt(3)
    if flat_top:  # columns along u, alternating offset in v
        du, dv = s * math.sqrt(3) / 2, s
        hu, hv = r, HEX_AF / 2
    else:         # rows along v, alternating offset in u
        du, dv = s, s * math.sqrt(3) / 2
        hu, hv = HEX_AF / 2, r
    nu = int((u1 - u0 + 4 * du) / du)
    nv = int((v1 - v0 + 4 * dv) / dv)
    cand = []
    for i in range(-2, nu):
        for j in range(-2, nv):
            if flat_top:
                u, v = u0 + i * du, v0 + j * dv + (dv / 2 if i % 2 else 0)
            else:
                u, v = u0 + i * du + (du / 2 if j % 2 else 0), v0 + j * dv
            cand.append((u, v))
    cand = np.array(cand)
    # centre the grid: shift it so the bounding box of the valid hexagons is centred
    best = None
    for su in np.linspace(0, du, 12, endpoint=False):
        for sv in np.linspace(0, dv, 12, endpoint=False):
            c = cand + [su, sv]
            ok = (c[:, 0] - hu >= u0) & (c[:, 0] + hu <= u1) & (c[:, 1] - hv >= v0) & (c[:, 1] + hv <= v1)
            if not ok.any():
                continue
            k = c[ok]
            bal = abs((k[:, 0].min() - hu - u0) - (u1 - k[:, 0].max() - hu)) + \
                abs((k[:, 1].min() - hv - v0) - (v1 - k[:, 1].max() - hv))
            score = (-ok.sum(), bal)
            if best is None or score < best[0]:
                best = (score, k)
    poly = hexagon(HEX_AF, flat_top)
    return CrossSection([[(u + x, v + y) for x, y in poly] for u, v in best[1]])


# ----------------------------------------------------------------- ORGANIC PATTERN (VORONOI)
def _clip(poly, a, b, c):
    """Sutherland-Hodgman: keeps the part where a*u + b*v <= c."""
    out = []
    n = len(poly)
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if fp * fq < 0:
            t = fp / (fp - fq)
            out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out


def _poisson(u0, u1, v0, v1, r, rng, tries=6000, rfun=None):
    """Poisson-disc sampling: constant r, or rfun(u, v) -> local minimum distance (gradient)."""
    pts, rads = [], []
    for _ in range(tries * (3 if rfun else 1)):
        p = (rng.uniform(u0, u1), rng.uniform(v0, v1))
        rr = (rfun(*p) if rfun else r) * rng.uniform(0.88, 1.12)
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 >= ((rr + rq) / 2) ** 2 for q, rq in zip(pts, rads)):
            pts.append(p)
            rads.append(rr)
    return np.array(pts)


def organic_holes(u0, u1, v0, v1, cell, rib, seed, up=None, grad=None):
    """Voronoi holes in the rectangle [u0,u1]x[v0,v1].
    up = +1/-1: print build direction along v (vertical walls) -> the 'ceiling' of each hole
    is closed at 45 degrees (no long bridges, no supports). up=None: horizontal top."""
    rng = np.random.default_rng(seed)
    rfun = None
    if grad:   # small at the edges -> large in the middle (smooth curve)
        half = min(u1 - u0, v1 - v0) / 2

        def rfun(u, v):
            d = min(u - u0, u1 - u, v - v0, v1 - v)
            t = min(max(d / half, 0.0), 1.0)
            t = t * t * (3 - 2 * t)
            return grad[0] + (grad[1] - grad[0]) * t
        cell = grad[0]
    pts = _poisson(u0 - cell, u1 + cell, v0 - cell, v1 + cell, cell, rng, rfun=rfun)
    rect = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    holes = []
    for i, p in enumerate(pts):
        if not (u0 - cell * 0.3 < p[0] < u1 + cell * 0.3 and v0 - cell * 0.3 < p[1] < v1 + cell * 0.3):
            continue
        poly = rect[:]
        d2 = ((pts - p) ** 2).sum(1)
        for j in np.argsort(d2)[1:25]:
            q = pts[j]
            a, b = q[0] - p[0], q[1] - p[1]
            c = (q[0] ** 2 + q[1] ** 2 - p[0] ** 2 - p[1] ** 2) / 2
            poly = _clip(poly, a, b, c)
            if len(poly) < 3:
                break
        if len(poly) < 3:
            continue
        cs = CrossSection([poly]).offset(-rib / 2, JoinType.Miter)
        if cs.is_empty():
            continue
        if up is not None:   # 45-degree roof in the print direction
            b = cs.bounds()
            w_top = (b[3] if up > 0 else -b[1])
            uc = (b[0] + b[2]) / 2
            big = 1e3
            cone = [(uc, up * w_top), (uc - big, up * (w_top - big)), (uc + big, up * (w_top - big))]
            if (cone[1][0] - cone[0][0]) * (cone[2][1] - cone[0][1]) - (cone[1][1] - cone[0][1]) * (cone[2][0] - cone[0][0]) < 0:
                cone = cone[::-1]                      # must be CCW, otherwise manifold treats it as empty
            cs = cs ^ CrossSection([cone])
        cs = cs.offset(-ROUND, JoinType.Round, quality=24).offset(ROUND, JoinType.Round, quality=24)
        loc = rfun(*p) if rfun else cell
        if cs.area() < (loc * 0.32) ** 2:
            continue
        holes.append(cs)
    out = holes[0]
    for h in holes[1:]:
        out = out + h
    return out


def pattern_holes(u0, u1, v0, v1, flat_top, seed, up=None):
    """Picks the pattern: hexagons (using flat_top) or Voronoi (up = print build direction)."""
    if PATTERN == "voronoi":
        if up is None:
            return organic_holes(u0, u1, v0, v1, CELL, RIB, seed)
        return organic_holes(u0, u1, v0, v1, CELL_WALL, RIB_WALL, seed, up=up)
    return hex_holes(u0, u1, v0, v1, flat_top)


def slab(cs, thickness):
    return Manifold.extrude(cs, thickness)


# ----------------------------------------------------------------- LEFT MODULE (in-use coordinates)
# X: 0 = left outer side -> W centre joint ; Y: 0 = front -> D back ; Z: 0 = base
def prism(tri, axis, a0, a1):
    pts = []
    for p, q in tri:
        for t in (a0, a1):
            pts.append({"x": (t, p, q), "y": (p, t, q)}[axis])
    return Manifold.hull_points(pts)


def build_left():
    plate = Manifold.cube([W, D, PT]).translate([0, 0, H_LEG])
    holes = pattern_holes(T + BORDER - 2, W - 5, BORDER, D - T - BORDER + 2, False, SEED)
    for _y, _z, (y0, y1), _a, _b in BOLTS:      # no holes above the bolt lugs
        holes = holes - CrossSection.square([LUG + 6, y1 - y0 + 6]).translate([W - LUG - 6, y0 - 3])
    plate = plate - slab(holes, PT + 2).translate([0, 0, H_LEG - 1])

    side = Manifold.cube([T, D, H_LEG + 0.01])
    sh = pattern_holes(WALL_FRAME, D - T - WALL_FRAME, FOOT, H_LEG - WALL_FRAME, True, SEED + 1, up=-1)
    if WALL_HEX:
        side = side - slab(sh, T + 2).rotate([90, 0, 90]).translate([-1, 0, 0])

    back = Manifold.cube([W, T, H_LEG + 0.01]).translate([0, D - T, 0])
    bh = pattern_holes(T + WALL_FRAME, W - LUG - 8, FOOT + 10, H_LEG - WALL_FRAME, True, SEED + 2, up=-1)
    if WALL_HEX:
        back = back - slab(bh, T + 2).rotate([90, 0, 0]).translate([0, D + 1, 0])

    apron = Manifold.cube([W - T, APRON_T, APRON + 0.01]).translate([T, 0, H_LEG - APRON])

    G, Z = GUSSET, H_LEG + 0.01
    parts = [plate, side, back, apron,
             prism([(T, Z), (T + G, Z), (T, Z - G)], "y", 0, D - T),                 # side
             prism([(D - T, Z), (D - T - G, Z), (D - T, Z - G)], "x", T, W),         # back
             prism([(APRON_T, Z), (APRON_T + 5, Z), (APRON_T, Z - 5)], "x", T, W),   # apron
             prism([(T, H_LEG - APRON), (T, Z), (T + APRON, Z)], "y", 0, APRON_T)]   # apron/side corner
    for _y, _z, (y0, y1), z0, z1 in BOLTS:
        parts.append(Manifold.cube([LUG, y1 - y0, z1 - z0 + 0.01]).translate([W - LUG, y0, z0]))
    m = parts[0]
    for p in parts[1:]:
        m = m + p
    return m


def bolt_cutters():
    """Through holes along X for assembly + hexagonal nut recess in the right module."""
    holes, nuts = None, None
    for y, z, *_ in BOLTS:
        h = Manifold.cylinder(2 * LUG + 2, BOLT_D / 2, BOLT_D / 2, 32).rotate([0, 90, 0]).translate([W - LUG - 1, y, z])
        hexp = CrossSection([hexagon(NUT_AF, flat_top=False)])
        n = Manifold.extrude(hexp, NUT_H + 1).rotate([0, 90, 0]).translate([W + LUG - NUT_H, y, z])
        holes = h if holes is None else holes + h
        nuts = n if nuts is None else nuts + n
    return holes + nuts


body = build_left()
cut = bolt_cutters()
left = body - cut
right = body.mirror([1, 0, 0]).translate([2 * W, 0, 0]) - cut   # right module, mirrored


# ----------------------------------------------------------------- G-CODE (PrusaSlicer command line)
def generate_gcode(stl_files, layer):
    """Slices with the user's presets + print_overrides.ini (a full print preset crashes the 2.9.6 CLI)."""
    import re
    import subprocess
    exe = ARGS.prusaslicer
    cfg = os.path.join(os.environ.get("APPDATA", ""), "PrusaSlicer")
    printer = os.path.join(cfg, "printer", ARGS.printer_preset + ".ini")
    filament = os.path.join(cfg, "filament", ARGS.filament_preset + ".ini")
    overrides = os.path.join(OUT, "print_overrides.ini")
    for p in (exe, printer, filament, overrides):
        if not os.path.exists(p):
            sys.exit(f"ERROR: cannot find {p}")
    res = []
    for stl in stl_files:
        out = stl[:-4] + f"_{layer:.2f}mm_PETG.gcode"
        r = subprocess.run([exe, "--load", printer, "--load", filament, "--load", overrides,
                            f"--layer-height={layer}", "--export-gcode", "--output", out, stl],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(out):
            sys.exit(f"ERROR: PrusaSlicer failed on {os.path.basename(stl)} (exit code {r.returncode})\n{r.stdout[-800:]}{r.stderr[-800:]}")
        txt = open(out, encoding="utf-8", errors="ignore").read()[-200000:]
        t = re.search(r"estimated printing time \(normal mode\) = (.+)", txt)
        g = re.search(r"total filament used \[g\] = ([\d.]+)", txt)
        tstr = t.group(1).strip() if t else "?"
        mins = sum(int(n) * {"d": 1440, "h": 60, "m": 1, "s": 1 / 60}[u] for n, u in re.findall(r"(\d+)([dhms])", tstr))
        res.append((mins, float(g.group(1)) if g else 0.0))
        print(f"  G-code {os.path.basename(out)}: {tstr}, {g.group(1) if g else '?'} g")
    return res   # [(minutes, grams)] for each STL


def for_print(m, x_off):
    """Flips the module (top on the bed), drops it to z=0 and centres it on the 210x210 bed."""
    p = m.translate([-x_off, 0, 0]).rotate([180, 0, 0])
    lo, hi = p.bounding_box()[:3], p.bounding_box()[3:]
    return p.translate([105 - (lo[0] + hi[0]) / 2, 105 - (lo[1] + hi[1]) / 2, -lo[2]])


def to_trimesh(m):
    import trimesh
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    f = np.asarray(mesh.tri_verts)
    return trimesh.Trimesh(vertices=v, faces=f, process=True)


tl, tr = to_trimesh(for_print(left, 0)), to_trimesh(for_print(right, W))
STL_LEFT = os.path.join(OUT, f"module_left{SUFFIX}.stl")
STL_RIGHT = os.path.join(OUT, f"module_right{SUFFIX}.stl")
tl.export(STL_LEFT)
tr.export(STL_RIGHT)

e = tl.extents
print(f"Module (print orientation) {e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f} mm  volume {tl.volume / 1000:.0f} cm3"
      f"  ~{tl.volume / 1000 * 1.27:.0f} g solid PETG  watertight={tl.is_watertight}/{tr.is_watertight}")
print(f"Both modules: {2 * W:.0f} x {D:.0f} x {H:.0f} mm  | clearance below {H_LEG:.0f}  | above {CAB_H - H:.0f}")
print(f"Space below: {2 * W - 2 * T:.0f} wide, {D - T:.0f} deep (+{CAB_D - D:.0f} of cabinet in front), "
      f"{H_LEG - APRON:.0f} high at the edge, {H_LEG - GUSSET:.0f} inside")

if ARGS.gcode:
    print(f"Slicing (layer {ARGS.layer} mm)...")
    _r = generate_gcode([STL_LEFT, STL_RIGHT], ARGS.layer)
    _m, _g = sum(r[0] for r in _r), sum(r[1] for r in _r)
    print(f"  Total for 2 modules: {int(_m // 60)}h{int(_m % 60):02d}, {_g:.0f} g")

if ARGS.no_preview:
    sys.exit(0)

# ----------------------------------------------------------------- PREVIEW
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection


def cup(x, y, z, ang, kind):
    d, tot = CUPS[kind]
    out = tot - d                       # handle overhang
    body = Manifold.cylinder(CUP_H, d / 2 * 0.85, d / 2, 48)
    ro = CUP_H * 0.32
    handle = Manifold.cylinder(9, ro, ro, 40) - Manifold.cylinder(11, ro - 9, ro - 9, 40).translate([0, 0, -1])
    handle = handle ^ Manifold.cube([ro, 2 * ro, 9]).translate([0, -ro, 0])
    handle = handle.scale([out / ro, 1, 1]).rotate([90, 0, 0]).translate([d / 2 - 2, 4.5, CUP_H * 0.5])
    return to_trimesh((body + handle).rotate([0, 0, ang]).translate([x, y, z]))


# 6 below and 6 on top: two rows of 3 (max 2 large cups per row below: 95+95+80 = 270 <= 282)
cups = []
for y, row in [(50, [("large", -90), ("small", -90), ("large", -90)]),
               (147, [("small", 135), ("large", 90), ("small", 45)])]:
    x = T + 6
    for kind, a in row:
        d = CUPS[kind][0]
        cups.append(cup(x + d / 2, y, 0, a, kind))
        x += d + 6
for y, row in [(50, [("large", -90), ("large", -90), ("large", -90)]),
               (148, [("small", 135), ("small", 90), ("small", 45)])]:
    x = 2
    for kind, a in row:
        d = CUPS[kind][0]
        cups.append(cup(x + d / 2, y, H, a, kind))
        x += d + 2.5
tla, tra = to_trimesh(left), to_trimesh(right)

LIGHT = np.array([-0.35, -0.75, 0.6]); LIGHT /= np.linalg.norm(LIGHT)


def render(ax, meshes, elev, azim, title, box=None):
    polys, cols = [], []
    for m, c, al in meshes:
        base = np.array(matplotlib.colors.to_rgb(c))
        shade = 0.45 + 0.55 * np.clip(m.face_normals @ LIGHT, 0, 1)
        rgb = np.clip(base[None, :] * shade[:, None], 0, 1)
        polys.append(m.vertices[m.faces])
        cols.append(np.hstack([rgb, np.full((len(m.faces), 1), al)]))
    ax.add_collection3d(Poly3DCollection(np.vstack(polys), facecolors=np.vstack(cols), edgecolor="none"))
    allv = np.vstack([m.vertices for m, _, _ in meshes])
    lo, hi = allv.min(0), allv.max(0)
    if box is not None:
        bx = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]]) * box[1] + box[0]
        ed = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
        ax.add_collection3d(Line3DCollection([[bx[a], bx[b]] for a, b in ed], colors="#8a6d4b", linewidths=1, linestyles="--"))
        lo, hi = np.minimum(lo, bx.min(0)), np.maximum(hi, bx.max(0))
    c = (lo + hi) / 2
    s = (hi - lo).max() / 2
    ax.set_xlim(c[0] - s, c[0] + s); ax.set_ylim(c[1] - s, c[1] + s); ax.set_zlim(c[2] - s, c[2] + s)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
    ax.set_title(title, fontsize=11)


WHITE = "#f2f0ea"
CUPC = "#5f8fc9"
fig = plt.figure(figsize=(20, 7), dpi=110)
render(fig.add_subplot(1, 3, 1, projection="3d"),
       [(tla, WHITE, 1.0), (tra, "#e6e2d8", 1.0)] + [(c, CUPC, 0.35) for c in cups],
       18, -62, "In the cabinet (dashed) with 12 cups (6 below, 6 on top)",
       box=(np.array([-(CAB_W - 2 * W) / 2, D - CAB_D, 0]), np.array([CAB_W, CAB_D, CAB_H])))
render(fig.add_subplot(1, 3, 2, projection="3d"),
       [(tla, WHITE, 1.0), (tra, "#e6e2d8", 1.0)], 28, 125, "Rear view: sides + back, M4 bolts in the middle")
render(fig.add_subplot(1, 3, 3, projection="3d"),
       [(tl, WHITE, 1.0)], 30, -60, f"Print orientation (top on the bed, no supports) - {PATTERN} pattern")
plt.tight_layout()
plt.savefig(os.path.join(OUT, f"preview{SUFFIX}.png"))
print("done ->", OUT)
