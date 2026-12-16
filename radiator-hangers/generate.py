"""
Radiator hangers - parametric model.

A J-shaped hanger for towels and bathrobes that threads between two neighbouring tubes of a towel radiator and
locks by gravity, like the fan heater hook: no screws, no glue. It fits between any two tubes.

Generates:
  hanger.stl   -> one hanger, lying on its side (no supports; the layers run along the load)
  preview.png
  (+ hanger_x1_PETG.gcode and hanger_x<count>_PETG.gcode with --gcode)

Usage:
  python generate.py                 # STL + preview
  python generate.py --check         # also simulate the installation and the stress
  python generate.py --gcode         # also slice one hanger and a plate of --count
Requires: pip install manifold3d trimesh matplotlib numpy scipy  (and PrusaSlicer for --gcode)
All dimensions are in mm. Side view: y = distance from the tube axis (wall on the left), z = height.
"""
import argparse
import math
import os
import re
import subprocess
import sys

import numpy as np
import trimesh
from manifold3d import Manifold, OpType

OUT = os.path.dirname(os.path.abspath(__file__))
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--tube", type=float, default=23.0, help="radiator tube diameter (default: 23)")
p.add_argument("--pitch", type=float, default=35.0, help="distance between the tube axes (default: 35)")
p.add_argument("--wall-tube", type=float, default=50.0, help="wall to the back of the tubes (default: 50)")
p.add_argument("--width", type=float, default=12.0, help="hanger width = print height (default: 12)")
p.add_argument("--opening", type=float, default=15.0, help="inner width of the J (default: 15)")
p.add_argument("--depth", type=float, default=22.0, help="inner depth of the J (default: 22)")
p.add_argument("--count", type=int, default=4, help="hangers on the multi-part plate (default: 4)")
p.add_argument("--check", action="store_true", help="simulate the installation and the stress")
p.add_argument("--gcode", action="store_true", help="also generate the G-code with PrusaSlicer")
p.add_argument("--no-preview", action="store_true", help="skip the PNG rendering")
p.add_argument("--prusaslicer", default=r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe")
p.add_argument("--printer-preset", default="Anycubic i3 Mega S - Copy")
p.add_argument("--filament", default="PETG BIANCO TAZZE @MEGA", help="PETG filament preset (sets M900 K0.8)")
A = p.parse_args()

# ----------------------------------------------------------------- PARAMETERS
HALF = 3.5              # half thickness
CLEAR = 0.6             # radial clearance on the tubes (same as the tested fan heater hook)
CHAMFER = 1.2           # on both side faces: no sharp edges against the fabric
DROP = 8.0              # straight part below the lower tube's axis
FLARE = 12.0            # the tip leans outwards by this angle (deg)
TIP = 4.6               # radius of the rounded tip

R_T = A.tube / 2
ORBIT = R_T + CLEAR + HALF
R_J = A.opening / 2 + HALF
if 2 * ORBIT > A.pitch - 0.2:
    sys.exit("ERROR: the gap between the tubes is too small for this thickness: lower HALF")


# ----------------------------------------------------------------- CENTRELINE: list of (y, z, radius)
def arc(c, r, a0, a1, half=HALF, step=4):
    n = max(2, int(abs(a1 - a0) / step) + 1)
    return [(c[0] + r * math.cos(math.radians(t)), c[1] + r * math.sin(math.radians(t)), half)
            for t in np.linspace(a0, a1, n)]


w = math.degrees(math.acos(2 * ORBIT / A.pitch))      # where the path leaves one tube for the other
finger = arc((0, A.pitch), ORBIT, 168, 270 - w)
for i in range(4):                                    # thinner, rounded finger tip: easier to insert
    finger[i] = (*finger[i][:2], HALF - 0.9 + 0.3 * i)
cup = (ORBIT + R_J, -DROP)
j = arc(cup, R_J, 180, 360 - FLARE)
rise = (A.depth - A.opening / 2 - TIP) / math.cos(math.radians(FLARE))
LOAD = (cup[0], cup[1] - A.opening / 2)               # where the loop of the towel rests
tip = (j[-1][0] + rise * math.sin(math.radians(FLARE)), j[-1][1] + rise * math.cos(math.radians(FLARE)), TIP)
LINE = finger + arc((0, 0), ORBIT, 90 - w, 0) + j + [tip]


# ----------------------------------------------------------------- SOLID
def puck(y, z, r):
    c, s = CHAMFER, 48
    return (Manifold.cylinder(c, r - c, r, s) + Manifold.cylinder(A.width - 2 * c, r, r, s).translate([0, 0, c])
            + Manifold.cylinder(c, r, r - c, s).translate([0, 0, A.width - c])).translate([y, z, 0])


ps = [puck(*q) for q in LINE]
hanger = Manifold.batch_boolean([Manifold.batch_hull([a, b]) for a, b in zip(ps, ps[1:])], OpType.Add)
g = hanger.to_mesh()
t = trimesh.Trimesh(g.vert_properties[:, :3], g.tri_verts, process=True)
t.apply_translation(-t.bounds[0])
STL = os.path.join(OUT, "hanger.stl")
t.export(STL)
print(f"hanger: {' x '.join(f'{v:.1f}' for v in t.extents)} mm, {t.volume / 1000:.1f} cm3, "
      f"watertight={t.is_watertight}, bodies={len(hanger.decompose())}")


# ----------------------------------------------------------------- CHECKS (2D, the hanger is a chain of discs)
def check(tube, kg=3.0):
    from scipy.ndimage import label
    q = []
    for a, b in zip(LINE, LINE[1:]):
        n = max(1, int(math.dist(a[:2], b[:2])))
        q += [np.array(a) + (np.array(b) - a) * i / n for i in range(n)]
    q = np.array(q + [LINE[-1]])
    r = tube / 2
    Y, Z, T = np.arange(-30, 101, 1.0), np.arange(-40, 41, 1.0), np.arange(-12, 121, 2.0)
    free = np.zeros((len(T), len(Y), len(Z)), bool)
    out = np.zeros_like(free)
    gy, gz = np.meshgrid(Y, Z, indexing="ij")
    for i, a in enumerate(np.radians(T)):
        d, front = np.full(gy.shape, 1e9), np.full(gy.shape, 1e9)
        for y, z, h in q:
            y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
            for k in range(-2, 4):                    # tubes above and below too
                d = np.minimum(d, np.hypot(y + gy, z + gz - k * A.pitch) - h - r)
            front = np.minimum(front, y + gy - h)
        free[i] = (d >= 0) & (front >= -r - A.wall_tube)
        out[i] = front > r

    def escapes(limit):
        f = free & (T[:, None, None] <= limit)
        lab, _ = label(f)
        home = lab[abs(T) < 5][:, abs(Y) <= 2][:, :, abs(Z) <= 2]
        return bool(set(home[home > 0]) & set(lab[out & f]))
    angle = next((a for a in T[T >= 0] if escapes(a)), None)
    print(f"tube {tube:g}: goes in from the front = {angle is not None}; arm must be swung up {angle} deg to come off")
    W = kg * 9.81
    F = W * LOAD[0] / A.pitch
    s = 0
    for y, z, h in q:
        M = F * max(0, A.pitch - z) if z > ORBIT * math.sin(math.radians(90 - w)) else W * abs(LOAD[0] - y)
        wall = min(1.55, h)
        s = max(s, M * h / (A.width * ((2 * h) ** 3 - (2 * (h - wall)) ** 3) / 12))
    print(f"  load {kg:g} kg: peak bending stress {s:.1f} MPa (perimeters only)")


if A.check:
    for tube in (A.tube - 1, A.tube, A.tube + 1):
        check(tube)

# ----------------------------------------------------------------- G-CODE
if A.gcode:
    cfg = os.path.join(os.environ.get("APPDATA", ""), "PrusaSlicer")
    ini = [os.path.join(cfg, "printer", A.printer_preset + ".ini"),
           os.path.join(cfg, "filament", A.filament + ".ini"), os.path.join(OUT, "print_overrides.ini")]
    for f in [A.prusaslicer, *ini]:
        if not os.path.exists(f):
            sys.exit(f"ERROR: cannot find {f}")
    for n in sorted({1, A.count}):
        out = os.path.join(OUT, f"hanger_x{n}_PETG.gcode")
        r = subprocess.run([A.prusaslicer, *sum((["--load", f] for f in ini), []), "--duplicate", str(n),
                            "--export-gcode", "--output", out, STL], capture_output=True, text=True)
        if r.returncode or not os.path.exists(out):
            sys.exit(f"ERROR: PrusaSlicer failed (exit code {r.returncode})\n{r.stdout[-800:]}{r.stderr[-800:]}")
        txt = open(out, encoding="utf-8", errors="ignore").read()
        tm = re.search(r"estimated printing time \(normal mode\) = (.+)", txt)
        gr = re.search(r"total filament used \[g\] = ([\d.]+)", txt)
        print(f"G-code {os.path.basename(out)}: {tm.group(1) if tm else '?'}, {gr.group(1) if gr else '?'} g")

if A.no_preview:
    sys.exit(0)

# ----------------------------------------------------------------- PREVIEW
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Rectangle
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

fig = plt.figure(figsize=(12, 6.5), facecolor="white")
ax = fig.add_axes([0.05, 0.08, 0.42, 0.84])
ax.add_patch(Rectangle((-R_T - A.wall_tube - 8, -70), 8, 180, color="#c9b79f"))
for k in (-1, 0, 1, 2):
    ax.add_patch(Circle((0, k * A.pitch), R_T, fc="#f7f4ec", ec="#8d8577", lw=1.5))
for poly in hanger.slice(A.width / 2).to_polygons():
    ax.fill(*np.array(poly).T, color="#2a78b8", zorder=5)
ax.annotate("load", LOAD, (LOAD[0], LOAD[1] - 32), ha="center", color="#b5452c",
            arrowprops=dict(arrowstyle="<-", color="#b5452c"), zorder=6)
ax.set(xlim=(-72, 55), ylim=(-55, 90), aspect="equal", title="Side view (wall on the left)")
ax.set_xlabel("mm from the tube axis")
ax = fig.add_axes([0.5, 0.05, 0.5, 0.88], projection="3d")
light = np.array([-0.4, -0.6, 0.7]) / np.linalg.norm([0.4, 0.6, 0.7])
shade = 0.5 + 0.5 * np.clip(t.face_normals @ light, 0, 1)
ax.add_collection3d(Poly3DCollection(t.triangles, facecolors=shade[:, None] * np.array([[0.25, 0.6, 0.9]])))
e = np.array(t.extents)
ax.set(xlim=(0, e[0]), ylim=(0, e[1]), zlim=(0, e[2]), title="Print orientation (no supports)")
ax.set_box_aspect(e, zoom=1.2)
ax.view_init(40, -65)
ax.set_axis_off()
fig.savefig(os.path.join(OUT, "preview.png"), dpi=110)
print("preview.png")
