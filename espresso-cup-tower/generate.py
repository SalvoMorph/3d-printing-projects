"""
Espresso cup & saucer tower - parametric model (default cabinet: 240 x 240 x 330 mm inside).

STACKABLE shelves, each made of two halves (left/right) joined in the middle with 3 M4x25 bolts + nuts:
  - perforated top (Voronoi, gradient Voronoi or bubbles), perforated outer side and back, front apron,
  - two rear columns with holes for the alignment PINS between one shelf and the next.
Printing: each half UPSIDE DOWN (top on the bed) -> no supports.

Examples:
  python generate.py                                # Voronoi, default sizes -> STL + preview
  python generate.py bubbles --gcode                # bubble pattern, STL + PETG G-code at 0.24 mm
  python generate.py --clearance 80 --gcode         # taller cups
  python generate.py --cabinet 250 240 330 --shelves 3 --seed 12 --gcode --layer 0.28
  python generate.py -h                             # all options

Outputs: shelf_left.stl, shelf_right.stl, pins.stl, preview_<pattern>.png  (+ *_<layer>mm_PETG.gcode with --gcode)
Requires: pip install manifold3d trimesh matplotlib numpy  (and PrusaSlicer for --gcode)
"""
import math
import os

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

import sys

OUT = os.path.dirname(os.path.abspath(__file__))

def _args(patterns, default_pattern, d):
    import argparse
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("pattern", nargs="?", default=default_pattern, choices=patterns, help=f"hole pattern (default: {default_pattern})")
    p.add_argument("--cabinet", nargs=3, type=float, metavar=("W", "D", "H"), default=d["cabinet"],
                   help=f"cabinet inside dimensions in mm (default: {' '.join(str(int(v)) for v in d['cabinet'])})")
    p.add_argument("--gap", type=float, default=d["gap"], help=f"clearance per side between shelf and cabinet, mm (default: {d['gap']})")
    p.add_argument("--depth", type=float, default=d["depth"], help=f"shelf depth, mm, max 205 (default: {d['depth']})")
    p.add_argument("--clearance", type=float, default=d["clearance"], help=f"free height under the top, mm (default: {d['clearance']})")
    p.add_argument("--top-thickness", type=float, default=d["pt"], help=f"mm (default: {d['pt']})")
    p.add_argument("--wall-thickness", type=float, default=d["t"], help=f"mm (default: {d['t']})")
    p.add_argument("--cell", type=float, default=None, help="average size of the cells/holes in the top, mm")
    p.add_argument("--seed", type=int, default=7, help="random design number (Voronoi, gradient, bubbles)")
    for extra in d.get("extra", []):
        p.add_argument(*extra[0], **extra[1])
    p.add_argument("--gcode", action="store_true", help="also generate G-code with PrusaSlicer")
    p.add_argument("--layer", type=float, default=0.24, help="layer height for the G-code (default: 0.24)")
    p.add_argument("--no-preview", action="store_true", help="skip the PNG rendering (faster)")
    p.add_argument("--prusaslicer", default=r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe",
                   help="path to prusa-slicer-console")
    p.add_argument("--printer-preset", default="Anycubic i3 Mega S - PLA ROSSO", help="PrusaSlicer printer preset name")
    p.add_argument("--filament-preset", default="PETG BIANCO TAZZE @MEGA", help="PrusaSlicer filament preset name")
    return p.parse_args()

ARGS = _args(["voronoi", "gradient", "bubbles"], "voronoi",
             {"cabinet": [240.0, 240.0, 330.0], "gap": 2.0, "depth": 200.0, "clearance": 75.0, "pt": 4.0, "t": 3.0,
              "extra": [(("--shelves",), {"type": int, "default": 3, "help": "number of stacked shelves (default: 3)"})]})

# ----------------------------------------------------------------- PARAMETERS (mm)
CAB_W, CAB_D, CAB_H = ARGS.cabinet                  # cabinet inside
CUP_SIZES = [(70, 62), (66, 58), (62, 55)]          # cups (diameter, height) - ESTIMATED, to be confirmed
CUP_HANDLE = 20.0                                   # handle overhang
SAUCER_D, SAUCER_PITCH, SAUCERS_PER_STACK = 120.0, 10.0, 7   # saucers - ESTIMATED

LEVELS = ARGS.shelves
W = (CAB_W - 2 * ARGS.gap) / 2   # width of one half (240 - 2x2 = 236 -> 118)
D = ARGS.depth   # depth (bed is 210)
H_LEG = ARGS.clearance   # clearance under each top
PT = ARGS.top_thickness   # top thickness (cups are light)
T = ARGS.wall_thickness   # side and back thickness
APRON = 8.0        # front apron under the top -> 67 mm clearance at the front
APRON_T = 5.0
GUSSET = 6.0

# organic pattern (Voronoi): irregular cells with rounded ribs
CELL = ARGS.cell or 19.0   # average distance between cell centres (top) -> holes ~15-20 mm, smaller than a cup's foot
CELL_WALL = CELL * 17 / 19   # same on the walls (17 mm with the default cell)
RIB = 2.6          # rib between cells (top)
RIB_WALL = 2.4
ROUND = 2.5        # fillet radius of the cell corners
SEED = ARGS.seed   # change the seed for a different design
PATTERN = ARGS.pattern   # "voronoi", "gradient" or "bubbles"
GRAD_PLATE = (10.0, 21.0)   # gradient: distance between cell centres near the edge / in the middle (top)
GRAD_WALL = (10.0, 22.0)    # same for the walls
BUBBLE_D = (7.0, 22.0)   # min/max bubble diameter on the top
BUBBLE_D_WALL = (6.0, 18.0)
HEX_AF = 16.0      # (unused: kept for the honeycomb helpers)
BORDER = 8.0
WALL_FRAME = 8.0
FOOT = 8.0

COL = 12.0                       # rear columns (side length) with pin hole
PIN_D, PIN_HOLE, PIN_DEPTH = 5.0, 5.4, 8.0
PIN_L = 2 * PIN_DEPTH + PT - 1   # pin: 8 in the column above + top + 8 in the column below

LUG = 12.0
BOLT_D, NUT_AF, NUT_H = 4.4, 7.4, 4.0
BOLTS = [  # (y, z) of the centre bolts; the lugs are the thickened front apron and the inner column
    (10.0, H_LEG - APRON / 2 - 1),
    (D - T - COL / 2, H_LEG - 10),
    (D - T - COL / 2, 10.0),
]
H = H_LEG + PT

_err = []
if W > 205 or D > 205:
    _err.append(f"the shelf half {W:.0f} x {D:.0f} mm does not fit on the 210 x 210 bed (max 205)")
if D > CAB_D:
    _err.append(f"depth {D:.0f} is larger than the cabinet ({CAB_D:.0f})")
if LEVELS * H >= CAB_H:
    _err.append(f"{LEVELS} shelves of {H:.0f} mm = {LEVELS * H:.0f} mm: they do not fit in a cabinet {CAB_H:.0f} high")
if _err:
    sys.exit("ERROR: " + "; ".join(_err))
if CAB_H - LEVELS * H < SAUCERS_PER_STACK * SAUCER_PITCH + 5:
    print(f"WARNING: {CAB_H - LEVELS * H:.0f} mm left at the top, the stack of {SAUCERS_PER_STACK} saucers "
          f"needs ~{SAUCERS_PER_STACK * SAUCER_PITCH:.0f}")


# ----------------------------------------------------------------- HELPERS
def hexagon(af, flat_top):
    r = af / math.sqrt(3)
    a0 = 0 if flat_top else 30
    return [(r * math.cos(math.radians(a0 + 60 * k)), r * math.sin(math.radians(a0 + 60 * k))) for k in range(6)]


def hex_holes(u0, u1, v0, v1, flat_top):
    """Hexagons fully contained in the rectangle [u0,u1]x[v0,v1], centred grid."""
    s = HEX_AF + RIB
    r = HEX_AF / math.sqrt(3)
    pts = []
    if flat_top:  # columns along u, alternate offset in v
        du, dv = s * math.sqrt(3) / 2, s
        hu, hv = r, HEX_AF / 2
    else:         # rows along v, alternate offset in u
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
    """Constant r, or rfun(u, v) -> local minimum distance (gradient)."""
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
    if grad:   # small at the edge -> large in the middle (smooth curve)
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
                cone = cone[::-1]                      # CCW, otherwise manifold treats it as empty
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


# ----------------------------------------------------------------- BUBBLE PATTERN
def bubble_holes(u0, u1, v0, v1, dmin, dmax, rib, seed, up=None, avoid=()):
    """Random circles of varying diameter, packed with a minimum rib 'rib'.
    up=+1/-1 (walls): each bubble becomes a teardrop with its tip at 45 degrees pointing up WHEN PRINTED."""
    rng = np.random.default_rng(seed)
    placed = []
    for target in np.linspace(dmax, dmin, 14):          # large ones first, then fill with small ones
        for _ in range(700):
            d = target * rng.uniform(0.9, 1.05)
            r = d / 2
            extra = r * (math.sqrt(2) - 1) if up is not None else 0.0   # the teardrop tip sticks out
            u = rng.uniform(u0 + r, u1 - r)
            lo, hi = v0 + r, v1 - r
            if up is not None:
                if up > 0: hi -= extra
                else: lo += extra
            if lo >= hi:
                continue
            v = rng.uniform(lo, hi)
            if any(ax0 - r - rib < u < ax1 + r + rib and ay0 - r - rib < v < ay1 + r + rib for ax0, ay0, ax1, ay1 in avoid):
                continue
            if all(math.hypot(u - pu, v - pv) >= r + pr + rib for pu, pv, pr in placed):
                placed.append((u, v, r))
    out = None
    for u, v, r in placed:
        c = CrossSection.circle(r, 40).translate([u, v])
        if up is not None and r > 3.5:
            tip = r * math.sqrt(2)
            k = r / math.sqrt(2)
            tri = [(u - k, v + up * k), (u + k, v + up * k), (u, v + up * tip)]
            if up < 0:
                tri = tri[::-1]
            if (tri[1][0] - tri[0][0]) * (tri[2][1] - tri[0][1]) - (tri[1][1] - tri[0][1]) * (tri[2][0] - tri[0][0]) < 0:
                tri = tri[::-1]
            c = c + CrossSection([tri])
        out = c if out is None else out + c
    return out


def pattern_holes(u0, u1, v0, v1, kind, seed, up=None, avoid=()):
    if PATTERN == "bubbles":
        dmin, dmax = BUBBLE_D if kind == "top" else BUBBLE_D_WALL
        return bubble_holes(u0, u1, v0, v1, dmin, dmax, RIB if kind == "top" else RIB_WALL, seed, up, avoid)
    cell, rib = (CELL, RIB) if kind == "top" else (CELL_WALL, RIB_WALL)
    grad = (GRAD_PLATE if kind == "top" else GRAD_WALL) if PATTERN == "gradient" else None
    return organic_holes(u0, u1, v0, v1, cell, rib, seed, up, grad)


def slab(cs, thickness):
    return Manifold.extrude(cs, thickness)


def prism(tri, axis, a0, a1):
    pts = []
    for p, q in tri:
        for t in (a0, a1):
            pts.append({"x": (t, p, q), "y": (p, t, q)}[axis])
    return Manifold.hull_points(pts)


def to_trimesh(m):
    import trimesh
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    f = np.asarray(mesh.tri_verts)
    return trimesh.Trimesh(vertices=v, faces=f, process=True)


# ----------------------------------------------------------------- LEFT HALF SHELF (in-use coordinates)
# X: 0 = outer side -> W centre ; Y: 0 = front -> D back ; Z: 0 = base
PINS_XY = [(T + COL / 2, D - T - COL / 2), (W - COL / 2, D - T - COL / 2)]   # outer and inner column


def build_left():
    plate = Manifold.cube([W, D, PT]).translate([0, 0, H_LEG])
    holes = pattern_holes(T + BORDER - 2, W - 4, BORDER, D - T - BORDER + 2, "top", SEED,
                          avoid=[(W - LUG - 5, 0, W, 26), (0, D - T - COL - 6, W, D)])
    holes = holes - CrossSection.square([LUG + 5, 26]).translate([W - LUG - 5, 0])            # front bolt lug
    holes = holes - CrossSection.square([W, COL + 6]).translate([0, D - T - COL - 6])          # column strip
    plate = plate - slab(holes, PT + 2).translate([0, 0, H_LEG - 1])

    side = Manifold.cube([T, D, H_LEG + 0.01])
    sh = pattern_holes(WALL_FRAME, D - T - COL - WALL_FRAME, FOOT, H_LEG - WALL_FRAME, "wall", SEED + 1, up=-1)
    side = side - slab(sh, T + 2).rotate([90, 0, 90]).translate([-1, 0, 0])

    back = Manifold.cube([W, T, H_LEG + 0.01]).translate([0, D - T, 0])
    bh = pattern_holes(T + COL + WALL_FRAME - 4, W - COL - WALL_FRAME + 4, FOOT, H_LEG - WALL_FRAME, "wall", SEED + 2, up=-1)
    back = back - slab(bh, T + 2).rotate([90, 0, 0]).translate([0, D + 1, 0])

    apron = Manifold.cube([W - T, APRON_T, APRON + 0.01]).translate([T, 0, H_LEG - APRON])
    cols = [Manifold.cube([COL, COL, H_LEG + 0.01]).translate([x - COL / 2, y - COL / 2, 0]) for x, y in PINS_XY]
    lug_front = Manifold.cube([LUG, 20, APRON + 0.01]).translate([W - LUG, 0, H_LEG - APRON])

    G, Z = GUSSET, H_LEG + 0.01
    parts = [plate, side, back, apron, lug_front, *cols,
             prism([(T, Z), (T + G, Z), (T, Z - G)], "y", 0, D - T),
             prism([(D - T, Z), (D - T - G, Z), (D - T, Z - G)], "x", T, W),
             prism([(APRON_T, Z), (APRON_T + 4, Z), (APRON_T, Z - 4)], "x", T, W),
             prism([(T, H_LEG - APRON), (T, Z), (T + APRON, Z)], "y", 0, APRON_T)]
    m = parts[0]
    for p in parts[1:]:
        m = m + p
    # pin holes: under the column (for the shelf below) and from the top into the column (for the shelf above)
    for x, y in PINS_XY:
        m = m - Manifold.cylinder(PIN_DEPTH + 1, PIN_HOLE / 2, PIN_HOLE / 2, 32).translate([x, y, -1])
        m = m - Manifold.cylinder(PT + PIN_DEPTH + 1, PIN_HOLE / 2, PIN_HOLE / 2, 32).translate([x, y, H - PT - PIN_DEPTH])
    return m


def bolt_cutters():
    cut = None
    for y, z in BOLTS:
        h = Manifold.cylinder(2 * LUG + 2, BOLT_D / 2, BOLT_D / 2, 32).rotate([0, 90, 0]).translate([W - LUG - 1, y, z])
        n = Manifold.extrude(CrossSection([hexagon(NUT_AF, flat_top=False)]), NUT_H + 1).rotate([0, 90, 0]).translate([W + LUG - NUT_H, y, z])
        cut = h + n if cut is None else cut + h + n
    return cut


body = build_left()
cut = bolt_cutters()
left = body - cut
right = body.mirror([1, 0, 0]).translate([2 * W, 0, 0]) - cut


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
    p = m.translate([-x_off, 0, 0]).rotate([180, 0, 0])
    lo, hi = p.bounding_box()[:3], p.bounding_box()[3:]
    return p.translate([105 - (lo[0] + hi[0]) / 2, 105 - (lo[1] + hi[1]) / 2, -lo[2]])


tl, tr = to_trimesh(for_print(left, 0)), to_trimesh(for_print(right, W))
tl.export(os.path.join(OUT, "shelf_left.stl"))
tr.export(os.path.join(OUT, "shelf_right.stl"))
n_pins = 4 * (LEVELS - 1)
pin = Manifold.cylinder(PIN_L, PIN_D / 2, PIN_D / 2, 32)
pins = None
for i in range(n_pins):
    p = pin.translate([i * 10.0, 0, 0])
    pins = p if pins is None else pins + p
to_trimesh(pins).export(os.path.join(OUT, "pins.stl"))

e = tl.extents
print(f"Shelf half (as printed) {e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f}  volume {tl.volume / 1000:.0f} cm3  watertight={tl.is_watertight}/{tr.is_watertight}")
print(f"Full shelf {2 * W:.0f} x {D:.0f} x {H:.0f}; tower of {LEVELS} shelves {LEVELS * H:.0f} high; {CAB_H - LEVELS * H:.0f} left above")
print(f"Clearance under each top {H_LEG - APRON:.0f} at the front / {H_LEG - GUSSET:.0f} inside; usable width {2 * W - 2 * T:.0f}")
print(f"Stack of {SAUCERS_PER_STACK} saucers ~{SAUCERS_PER_STACK * SAUCER_PITCH:.0f} mm; pins: {n_pins} x d{PIN_D} L{PIN_L:.0f}; M4x25 bolts: {3 * LEVELS}")


if ARGS.gcode:
    print(f"Slicing (layer {ARGS.layer} mm)...")
    _r = generate_gcode([os.path.join(OUT, n) for n in ("shelf_left.stl", "shelf_right.stl", "pins.stl")], ARGS.layer)
    _m = LEVELS * (_r[0][0] + _r[1][0]) + _r[2][0]
    _g = LEVELS * (_r[0][1] + _r[1][1]) + _r[2][1]
    print(f"  Total ({LEVELS} x left + {LEVELS} x right + pins): {int(_m // 60)}h{int(_m % 60):02d}, {_g:.0f} g")

if ARGS.no_preview:
    sys.exit(0)

# ----------------------------------------------------------------- PREVIEW
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection


def cup(x, y, z, ang, size):
    d, h = size
    body = Manifold.cylinder(h, d / 2 * 0.72, d / 2, 40)
    ro = h * 0.3
    handle = Manifold.cylinder(6, ro, ro, 32) - Manifold.cylinder(8, ro - 6, ro - 6, 32).translate([0, 0, -1])
    handle = handle ^ Manifold.cube([ro, 2 * ro, 6]).translate([0, -ro, 0])
    handle = handle.scale([CUP_HANDLE / ro, 1, 1]).rotate([90, 0, 0]).translate([d / 2 - 2, 3, h * 0.5])
    return to_trimesh((body + handle).rotate([0, 0, ang]).translate([x, y, z]))


def saucer_stack(x, y, z):
    s = None
    for k in range(SAUCERS_PER_STACK):
        p = Manifold.cylinder(SAUCER_PITCH - 1.5, SAUCER_D / 2 * 0.55, SAUCER_D / 2, 48).translate([x, y, z + k * SAUCER_PITCH])
        s = p if s is None else s + p
    return to_trimesh(s)


levels = []
for i in range(LEVELS):
    levels += [to_trimesh(left.translate([0, 0, i * H])), to_trimesh(right.translate([0, 0, i * H]))]

cups, saucers = [], []
x0 = T + 3


def row(y, z, n=3, start=0, ang=-90):
    x = x0 + 4
    for k in range(n):
        sz = CUP_SIZES[(start + k) % len(CUP_SIZES)]
        cups.append(cup(x + sz[0] / 2, y, z, ang, sz))
        x += sz[0] + 6


for y, a in [(-2, -90), (74, 180), (150, 0)]:          # cabinet floor: 9 (the first row sticks out into the 4 cm at the front)
    row(y, 0, start=int(y) % 3, ang=a)
for i in (1, 2):                                       # shelves 1 and 2: 6 each
    row(42, i * H, start=i, ang=-90)
    row(140, i * H, start=i + 1, ang=0)
# shelf 3: 2 saucer stacks staggered diagonally (2 x 120 do not fit side by side in 236) + 2 cups in the free corners
SAUCER_XY = [(T + 2 + SAUCER_D / 2, SAUCER_D / 2 + 2), (2 * W - T - 2 - SAUCER_D / 2, D - T - 2 - SAUCER_D / 2)]
for x, y in SAUCER_XY:
    saucers.append(saucer_stack(x, y, LEVELS * H))
saucer_gap = math.dist(*SAUCER_XY) - SAUCER_D
top_cups = [cup(T + 45, D - 45, LEVELS * H, 0, CUP_SIZES[1]), cup(2 * W - T - 45, 42, LEVELS * H, -90, CUP_SIZES[2])]
cups = cups[:20 - len(top_cups)] + top_cups   # 9 + 6 + 3 + 2 = 20 shown (capacity 23)
print(f"saucer stacks: {saucer_gap:.0f} mm between edges")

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


WHITE, WHITE2, CUPC, SAUC = "#f2f0ea", "#e6e2d8", "#8b5a3c", "#c9b79c"
cabinet_box = (np.array([-(CAB_W - 2 * W) / 2, D - CAB_D, 0]), np.array([CAB_W, CAB_D, CAB_H]))
cab_cm = "x".join(f"{v / 10:g}" for v in (CAB_W, CAB_D, CAB_H))
fig = plt.figure(figsize=(22, 15), dpi=100)
render(fig.add_subplot(2, 2, 1, projection="3d"),
       [(m, WHITE if i % 2 == 0 else WHITE2, 1.0) for i, m in enumerate(levels)]
       + [(c, CUPC, 0.45) for c in cups] + [(s, SAUC, 0.6) for s in saucers],
       16, -60, f"In the {cab_cm} cm cabinet: {len(cups)} cups + {2 * SAUCERS_PER_STACK} saucers (2 stacks)", box=cabinet_box)
expl = [to_trimesh(left.translate([0, 0, i * (H + 45)])) for i in range(LEVELS)] + \
       [to_trimesh(right.translate([25, 0, i * (H + 45)])) for i in range(LEVELS)]
render(fig.add_subplot(2, 2, 2, projection="3d"), [(m, WHITE, 1.0) for m in expl], 22, -55,
       f"Exploded: {LEVELS} stacked shelves, pattern: {PATTERN}")
lvl = [(to_trimesh(left), WHITE, 1.0), (to_trimesh(right), WHITE2, 1.0)]
render(fig.add_subplot(2, 2, 3, projection="3d"), lvl, 90, -90, "Top view: the surface the cups stand on")
render(fig.add_subplot(2, 2, 4, projection="3d"), [(tl, WHITE, 1.0)], 30, -60,
       "Print orientation (upside down): wall holes closed at 45 degrees")
plt.tight_layout()
plt.savefig(os.path.join(OUT, f"preview_{PATTERN}.png"))
print("done ->", OUT)
