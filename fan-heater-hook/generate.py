"""
Fan heater hook for a towel radiator - parametric model.

Hangs a small fan heater by its carry handle under a tubular towel radiator, at a set distance from the wall.
The hook threads between the two lowest tubes like a pegboard hook and locks by gravity: no screws, no glue.

Generates:
  hook.stl      -> the hook, lying on its side (no supports; the layers run along the load)
  fit_test.stl  -> a 4 mm slice of the tube end: print it first to check the fit on the radiator
  preview.png
  (+ *.gcode with --gcode)

Usage:
  python generate.py                       # STL + preview
  python generate.py --gcode               # also slice with PrusaSlicer (PETG)
  python generate.py --check               # also simulate the installation between the tubes and the sag
  python generate.py --tube 22 --pitch 35
Requires: pip install manifold3d trimesh matplotlib numpy scipy  (and PrusaSlicer for --gcode)
All dimensions are in mm. Side view: y = distance from the wall, z = height above the lowest tube's axis.
"""
import argparse
import math
import os
import re
import subprocess
import sys

import numpy as np
from manifold3d import Manifold, OpType

OUT = os.path.dirname(os.path.abspath(__file__))

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--tube", type=float, default=23.0, help="radiator tube diameter (default: 23, fits 22-24)")
p.add_argument("--pitch", type=float, default=35.0, help="distance between the axes of the two lowest tubes (default: 35)")
p.add_argument("--wall-tube", type=float, default=50.0, help="wall to the back of the tubes (default: 50)")
p.add_argument("--wall-gap", type=float, default=60.0, help="free space between wall and fan heater (default: 60)")
p.add_argument("--drum", type=float, default=45.0, help="how far the rear drum sticks out behind the handle (default: 45)")
p.add_argument("--handle-depth", type=float, default=40.0, help="handle depth, front to back (default: 40)")
p.add_argument("--drop", type=float, default=20.0, help="gap between the lowest tube and the top of the heater (default: 20)")
p.add_argument("--check", action="store_true", help="simulate the installation, the sag and the stress")
p.add_argument("--gcode", action="store_true", help="also generate the G-code with PrusaSlicer")
p.add_argument("--no-preview", action="store_true", help="skip the PNG rendering")
p.add_argument("--prusaslicer", default=r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe")
p.add_argument("--printer-preset", default="Anycubic i3 Mega S - Copy")
p.add_argument("--filament", default="PETG BIANCO TAZZE @MEGA", help="PETG filament preset (sets M900 K0.8)")
A = p.parse_args()

# ----------------------------------------------------------------- PARAMETERS
WIDTH = 28.0            # hook width = print height
CHAMFER = 1.0           # on both side faces
HALF = 4.0              # half thickness of the hook around the tubes
CLEAR = 0.6             # radial clearance on the tubes
SLOT_W, SLOT_H = 49.0, 14.5   # handle slot (ellipse), from the photo
BAR = 8.0               # handle material above the slot
SEAT_PLAY = 4.0         # seat length = handle depth + this
TONGUE = 7.0            # tongue thickness
LIP = 3.5               # lip height at the front of the tongue
PRE_TILT = 2.5          # arm turned up by this angle (deg): cancels the tilt caused by the play on the tubes
R_ELBOW = 12.0          # centreline radius of the elbow behind the handle

R_T = A.tube / 2
Y_T = A.wall_tube + R_T                              # tube axis
Y_BACK = A.wall_gap + A.drum                         # back of the handle
Y_MID = Y_BACK + A.handle_depth / 2
Z_TOP = -R_T - A.drop - BAR                          # top of the tongue = ceiling of the slot
Y_LIP = Y_BACK + A.handle_depth + SEAT_PLAY          # inner face of the lip
ORBIT = R_T + CLEAR + HALF                           # centreline radius around the tubes
if 2 * ORBIT > A.pitch - 0.2:
    sys.exit("ERROR: the gap between the tubes is too small for this thickness: lower HALF")


# ----------------------------------------------------------------- CENTRELINE: list of (y, z, radius)
def arc(c, r, a0, a1, half, step=4):
    n = max(2, int(abs(a1 - a0) / step) + 1)
    return [(c[0] + r * math.cos(math.radians(t)), c[1] + r * math.sin(math.radians(t)), half)
            for t in np.linspace(a0, a1, n)]


def inner_tangent(c1, r1, c2, r2):
    """Angle (deg) of the tangent point on circle 1; on circle 2 it is the opposite direction."""
    dy, dz = c2[0] - c1[0], c2[1] - c1[1]
    return math.degrees(math.atan2(dz, dy)), math.degrees(math.acos((r1 + r2) / math.hypot(dy, dz)))


T1, T2, T3 = (Y_T, 0.0), (Y_T, A.pitch), (Y_T, 2 * A.pitch)
d12, w12 = inner_tangent(T1, ORBIT, T2, ORBIT)
elbow = (Y_BACK - 2.0, Z_TOP - TONGUE / 2 + R_ELBOW)
d1e, w1e = inner_tangent(T1, ORBIT, elbow, R_ELBOW)

finger = arc(T2, ORBIT, 168, d12 - w12 + 180, HALF)
for i in range(4):                                   # thinner, rounded finger tip: easier to insert
    y, z, _ = finger[i]
    finger[i] = (y, z, HALF - 0.9 + 0.3 * i)


def turn(y, z, deg):                                 # rotation around the lowest tube
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return Y_T + (y - Y_T) * c - z * s, (y - Y_T) * s + z * c


wrap = arc(T1, ORBIT, d12 - w12, d1e + w1e + PRE_TILT, HALF)
arm = (arc(elbow, R_ELBOW, d1e + w1e + 180, 270, HALF)
        + [(Y_BACK + 4, Z_TOP - TONGUE / 2, TONGUE / 2), (Y_LIP + 0.5, Z_TOP - TONGUE / 2, TONGUE / 2),
           (Y_LIP + 2.8, Z_TOP + LIP - 2.5, 2.5)])
LINE = finger + wrap + [(*turn(y, z, PRE_TILT), r) for y, z, r in arm]


# ----------------------------------------------------------------- SOLID: x = width, from 0 to WIDTH
def puck(y, z, r, w):
    c = CHAMFER if w > 10 else 0.4
    s = 48
    m = (Manifold.cylinder(c, r - c, r, s) + Manifold.cylinder(w - 2 * c, r, r, s).translate([0, 0, c])
         + Manifold.cylinder(c, r, r - c, s).translate([0, 0, w - c]))
    return m.translate([y, z, 0])                    # print frame: X = y, Y = z, Z = width


def sweep(line, w):
    ps = [puck(*q, w) for q in line]
    return Manifold.batch_boolean([Manifold.batch_hull([a, b]) for a, b in zip(ps, ps[1:])],
                                  OpType.Add)


def crown(v):
    """Round the top of tongue and lip across the width to follow the elliptical slot of the handle."""
    v = np.array(v)
    off = (v[:, 2] - WIDTH / 2) / (SLOT_W / 2)
    sag = 0.85 * SLOT_H / 2 * (1 - np.sqrt(1 - np.clip(off, -.99, .99) ** 2))
    along = np.clip((v[:, 0] - (Y_BACK - 8)) / 8, 0, 1)
    up = np.clip((v[:, 1] - (Z_TOP - TONGUE)) / TONGUE, 0, 1)
    v[:, 1] -= sag * along * along * (3 - 2 * along) * up
    return v


def tilt(m, deg):
    return m.translate([-Y_T, 0, 0]).rotate([0, 0, deg]).translate([Y_T, 0, 0])


tongue, rest = tilt(sweep(LINE, WIDTH), -PRE_TILT).split_by_plane([1, 0, 0], Y_BACK - 8)
hook = tilt(rest + tongue.refine_to_length(1.5).warp_batch(crown), PRE_TILT)
n_tube = len(finger) + len(wrap)
fit_test = sweep(LINE[:n_tube] + [LINE[n_tube]], 4.0)


def mesh(m):
    import trimesh
    g = m.to_mesh()
    t = trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts, process=True)
    t.apply_translation(-t.bounds[0])
    return t


STL = {}
for name, m in (("hook", hook), ("fit_test", fit_test)):
    t = mesh(m)
    STL[name] = os.path.join(OUT, name + ".stl")
    t.export(STL[name])
    print(f"{name}: {' x '.join(f'{v:.1f}' for v in t.extents)} mm, {t.volume / 1000:.1f} cm3, "
          f"watertight={t.is_watertight}, bodies={len(m.decompose())}")
print(f"handle: back at {Y_BACK:.0f} mm, centre at {Y_MID:.0f} mm from the wall; tube axis at {Y_T:.0f} mm")


# ----------------------------------------------------------------- CHECKS (2D, the hook is a chain of discs)
def dense(step=1.0):
    q = []
    for a, b in zip(LINE, LINE[1:]):
        n = max(1, int(math.dist(a[:2], b[:2]) / step))
        q += [tuple(np.array(a) + (np.array(b) - a) * i / n) for i in range(n)]
    return np.array(q + [LINE[-1]])


def check(tube, kg=1.5):
    from scipy.ndimage import label
    from scipy.optimize import minimize
    q = dense()
    r, yt = tube / 2, A.wall_tube + tube / 2
    tubes = [(yt, 0.0), (yt, A.pitch), (yt, 2 * A.pitch)]
    rel = q[:, :2] - [Y_T, 0]

    def place(dy, dz, th):
        c, s = np.cos(th), np.sin(th)
        return (Y_T + dy + rel[:, 0] * c - rel[:, 1] * s, dz + rel[:, 0] * s + rel[:, 1] * c)

    def gaps(v):
        y, z = place(*v)
        return np.concatenate([np.hypot(y - a, z - b) - q[:, 2] - r for a, b in tubes[:2]])
    # rest pose: the load point sinks as low as the tubes allow
    ly, lz = turn(Y_MID, Z_TOP, PRE_TILT)
    ly -= Y_T
    best = min((minimize(lambda v: v[1] + ly * math.sin(v[2]) + lz * math.cos(v[2]), [yt - Y_T, 0, a],
                         constraints={"type": "ineq", "fun": gaps}, method="SLSQP", options={"maxiter": 300})
                for a in (0, -0.03)), key=lambda s: s.fun if gaps(s.x).min() > -0.02 else 1e9)
    dy, dz, th = best.x
    back = Y_T + dy + ly * math.cos(th) - lz * math.sin(th) - Y_MID
    print(f"tube {tube:.0f}: at rest seat slopes {math.degrees(th) + PRE_TILT:+.1f} deg, seat {best.fun - Z_TOP:+.1f} mm, "
          f"handle {back:+.1f} mm from the wall (contact {gaps(best.x).min():+.2f})")
    # installation: is the rest pose connected to a pose entirely in front of the tubes?
    Y, Z, T = np.arange(-30, 101, 1.0), np.arange(-40, 41, 1.0), np.radians(np.arange(-12, 121, 2.0))
    free = np.zeros((len(T), len(Y), len(Z)), bool)
    out = np.zeros_like(free)
    gy, gz = np.meshgrid(Y, Z, indexing="ij")
    for i, t in enumerate(T):
        y, z = place(0, 0, t)
        d = np.full(gy.shape, 1e9)
        front = np.full(gy.shape, 1e9)
        for a, b, rr in zip(y, z, q[:, 2]):
            for ty, tz in tubes:
                d = np.minimum(d, np.hypot(a + gy - ty, b + gz - tz) - rr - r)
            d = np.minimum(d, a + gy - rr)            # wall
            front = np.minimum(front, a + gy - rr)
        free[i], out[i] = d >= 0, front > yt + r
    lab, _ = label(free)
    home = lab[(abs(T) < math.radians(5))][:, abs(Y - (yt - Y_T)) <= 2][:, :, abs(Z) <= 2]
    ok = set(home[home > 0]) & set(lab[out & free])
    print(f"tube {tube:.0f}: can be inserted from the front = {bool(ok)}")
    # bending stress along the hook, load at the handle centre, shells only (3 perimeters, no infill)
    W = kg * 9.81
    s_max = 0
    F = W * (Y_MID - Y_T) / A.pitch                   # finger against the upper tube
    for y, z, h in q:
        if z > 2 * HALF:
            M = F * max(0, A.pitch - z)
        else:
            M = W * abs(Y_MID - y)
        wall = min(1.55, h)
        I = WIDTH * ((2 * h) ** 3 - (2 * (h - wall)) ** 3) / 12
        s_max = max(s_max, M * h / I)
    print(f"load {kg} kg: {F:.0f} N on the upper tube, peak bending stress {s_max:.1f} MPa")


if A.check:
    for tube in (22, 23, 24, 25):
        check(tube)


# ----------------------------------------------------------------- G-CODE
def gcode(name, extra):
    cfg = os.path.join(os.environ.get("APPDATA", ""), "PrusaSlicer")
    ini = [os.path.join(cfg, "printer", A.printer_preset + ".ini"),
           os.path.join(cfg, "filament", A.filament + ".ini"), os.path.join(OUT, "print_overrides.ini")]
    for f in [A.prusaslicer, *ini]:
        if not os.path.exists(f):
            sys.exit(f"ERROR: cannot find {f}")
    out = os.path.join(OUT, f"{name}_PETG.gcode")
    r = subprocess.run([A.prusaslicer, *sum((["--load", f] for f in ini), []), *extra, "--export-gcode",
                        "--output", out, STL[name]], capture_output=True, text=True)
    if r.returncode or not os.path.exists(out):
        sys.exit(f"ERROR: PrusaSlicer failed (exit code {r.returncode})\n{r.stdout[-800:]}{r.stderr[-800:]}")
    txt = open(out, encoding="utf-8", errors="ignore").read()
    t = re.search(r"estimated printing time \(normal mode\) = (.+)", txt)
    g = re.search(r"total filament used \[g\] = ([\d.]+)", txt)
    print(f"G-code {os.path.basename(out)}: {t.group(1) if t else '?'}, {g.group(1) if g else '?'} g")


if A.gcode:
    gcode("hook", [])
    gcode("fit_test", ["--ironing=0"])

if A.no_preview:
    sys.exit(0)

# ----------------------------------------------------------------- PREVIEW
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

fig = plt.figure(figsize=(13, 7.5), facecolor="white")
ax = fig.add_axes([0.05, 0.07, 0.43, 0.86])
ax.add_patch(Rectangle((-12, -290), 12, 400, color="#c9b79f"))
ft = Z_TOP + BAR                                      # top of the heater
ax.add_patch(FancyBboxPatch((Y_BACK + 3, ft - 232), A.handle_depth - 6, 229, boxstyle="round,pad=3",
                            fc="#f1efe9", ec="#a9a49a"))
ax.add_patch(Rectangle((A.wall_gap, ft - 155), A.drum, 120, fc="#e6e3db", ec="#a9a49a"))
ax.add_patch(Rectangle((Y_BACK, Z_TOP - SLOT_H), A.handle_depth, SLOT_H, fc="white", ec="#a9a49a"))
for i in range(3):
    ax.add_patch(Circle((Y_T, i * A.pitch), R_T, fc="#f7f4ec", ec="#8d8577", lw=1.5))
for poly in hook.slice(WIDTH / 2).to_polygons():
    ax.fill(*np.array(poly).T, color="#2a78b8", zorder=5)


def dim(x0, x1, z, text):
    ax.annotate("", (x0, z), (x1, z), arrowprops=dict(arrowstyle="<->", color="#333"), zorder=6)
    ax.text((x0 + x1) / 2, z + 3, text, ha="center", fontsize=9, zorder=6)


dim(0, A.wall_gap, ft - 95, f"{A.wall_gap:.0f} mm")
dim(0, A.wall_tube, 0, f"{A.wall_tube:.0f} mm")
ax.set(xlim=(-14, 175), ylim=(-275, 95), aspect="equal", title="Side view (wall on the left, heater simplified)")
ax.set_xlabel("mm from the wall")

ax = fig.add_axes([0.5, 0.05, 0.5, 0.88], projection="3d")
t = mesh(hook)
light = np.array([-0.4, -0.6, 0.7]) / np.linalg.norm([0.4, 0.6, 0.7])
shade = 0.5 + 0.5 * np.clip(t.face_normals @ light, 0, 1)
ax.add_collection3d(Poly3DCollection(t.triangles, facecolors=shade[:, None] * np.array([[0.25, 0.6, 0.9]])))
e = np.array(t.extents)
ax.set(xlim=(0, e[0]), ylim=(0, e[1]), zlim=(0, e[2]), title="Print orientation (no supports)")
ax.set_box_aspect(e, zoom=1.25)
ax.view_init(35, -65)
ax.set_axis_off()
fig.savefig(os.path.join(OUT, "preview.png"), dpi=110)
print("preview.png")
