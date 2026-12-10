"""
Mushroom toothpick jar - parametric model.

A jar that holds ~550 toothpicks standing up, closed by a screw-on mushroom-cap lid.
A fixed hole through one of the cap's dots lets one toothpick out at a time: tip the jar towards it.

Generates:
  jar.stl          -> the jar ("stem") with an external thread on the neck (print upright, no supports)
  cap.stl          -> the mushroom cap: internal thread, 45 degree underside, dispensing hole (print upright,
                      rim on the bed, no supports)
  dots.stl         -> the white dots, flat side down, to glue into the shallow pockets of the cap
                      (the ring-shaped one goes around the hole)
  preview.png
  (+ *_<layer>mm_<material>.gcode with --gcode)

Usage:
  python generate.py                 # STL + preview
  python generate.py --gcode         # also slice with PrusaSlicer (all parts in PLA, with ironing)
  python generate.py --inner-diameter 50 --hole 5
Requires: pip install manifold3d trimesh matplotlib numpy  (and PrusaSlicer for --gcode)
All dimensions are in mm.
"""
import math
import os
import sys

import numpy as np
from manifold3d import CrossSection, Manifold

OUT = os.path.dirname(os.path.abspath(__file__))
SEG = 96


def _args():
    import argparse
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--inner-diameter", type=float, default=55.2, help="jar inner diameter, mm (default: 55.2)")
    p.add_argument("--toothpick-length", type=float, default=65.0, help="toothpick length, mm (default: 65)")
    p.add_argument("--hole", type=float, default=4.5, help="dispensing hole diameter, mm (default: 4.5)")
    p.add_argument("--fit", type=float, default=0.4, help="radial clearance of the lid thread, mm (default: 0.4)")
    p.add_argument("--gcode", action="store_true", help="also generate the G-code with PrusaSlicer")
    p.add_argument("--layer", type=float, default=None,
                   help="same layer height for every part (default: jar 0.24, cap and dots 0.16)")
    p.add_argument("--no-preview", action="store_true", help="skip the PNG rendering (faster)")
    p.add_argument("--prusaslicer", default=r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe",
                   help="path to prusa-slicer-console.exe")
    p.add_argument("--printer-preset", default="Anycubic i3 Mega S - PLA ROSSO",
                   help="PrusaSlicer printer preset name (file in %%APPDATA%%\\PrusaSlicer\\printer)")
    p.add_argument("--cap-filament", default="PLA ROSSO @MEGA", help="filament preset for the cap")
    p.add_argument("--white-filament", default="PLA VELOCE @MEGA", help="filament preset for jar and dots")
    return p.parse_args()


ARGS = _args()

# ----------------------------------------------------------------- PARAMETERS
TP_D, TP_L = 2.0, ARGS.toothpick_length
IN_R = ARGS.inner_diameter / 2
WALL = 2.4
R = IN_R + WALL                 # jar outer radius
FLOOR = 2.0
NECK_H = 12.0                   # threaded neck
NECK_R = R - 3.4                # neck core radius: the cap skirt ends up flush with the jar body
NECK_IN_R = NECK_R - 2.2
THREAD_E, PITCH = 0.8, 3.0      # eccentric-twist thread: depth and pitch
FIT = ARGS.fit
LID_GAP = 0.5                   # gap between the neck top and the cap ceiling
BODY_H = TP_L + 2.5 + FLOOR - NECK_H - LID_GAP   # usable inner height = toothpick + 2.5 mm
HOLE_D = ARGS.hole
HOLE_X = NECK_IN_R - 4.4        # hole position: as far out as the funnel allows
FUNNEL_R = HOLE_D / 2 + 2.0

R_CAP, CAP_H = R + 10.0, 21.0   # mushroom cap radius and dome height
CAP_WALL = 7.0                  # minimum thickness of the dome above the inner cone
DOT_DEPTH = 1.2                 # depth of the dot pockets = thickness of the dot base
DOT_FIT = 0.15                  # radial clearance between dot and pocket

TOP_NECK = BODY_H + NECK_H
CEIL = TOP_NECK + LID_GAP       # cap ceiling at the rim of the neck
CONE_Z0 = BODY_H + 2.0
CAP_Z = CONE_Z0 + (R_CAP - R)   # 45 degree underside up to the rim of the cap

# dots: (distance from the axis, angle in radians, radius). The first one is the ring around the hole.
DOTS = [(HOLE_X, 0.0, 5.0), (0, 0, 6.0), (17, 2.1, 4.5), (19, 4.0, 5.5), (28, 1.1, 4.0),
        (29, 3.1, 4.2), (30, 5.0, 4.5), (11, 4.4, 3.5), (33, 2.2, 3.5), (31, -0.6, 3.6),
        (12, 1.2, 3.2), (24, -1.9, 3.8)]


# ----------------------------------------------------------------- HELPERS
def cyl(h, r, r2=None, seg=SEG):
    return Manifold.cylinder(h, r, r if r2 is None else r2, seg)


def thread(r, z0, h):
    cs = CrossSection.circle(r, SEG).translate([THREAD_E, 0])
    return Manifold.extrude(cs, h, n_divisions=int(h * 6), twist_degrees=360 * h / PITCH).translate([0, 0, z0])


def ellipsoid(a, b, c, seg=SEG):
    return Manifold.sphere(1.0, seg).scale([a, b, c])


def union(parts):
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def orient(m, p, n):
    """Moves a part built along +Z so that its axis follows n and its origin sits at p."""
    th = math.degrees(math.acos(np.clip(n[2], -1, 1)))
    ph = math.degrees(math.atan2(n[1], n[0]))
    return m.rotate([0, th, ph]).translate(list(p))


def cap_point(r, ang):
    x, y = r * math.cos(ang), r * math.sin(ang)
    z = CAP_Z + CAP_H * math.sqrt(max(0.0, 1 - (r / R_CAP) ** 2))
    n = np.array([x / R_CAP ** 2, y / R_CAP ** 2, (z - CAP_Z) / CAP_H ** 2])
    return np.array([x, y, z]), n / np.linalg.norm(n)


# ----------------------------------------------------------------- JAR
jar = cyl(BODY_H, R) + cyl(NECK_H, NECK_R).translate([0, 0, BODY_H]) + thread(NECK_R, BODY_H + 1.0, NECK_H - 2.0)
jar = jar - (cyl(BODY_H - 3.2 - FLOOR, IN_R).translate([0, 0, FLOOR])
             + cyl(3.2, IN_R, NECK_IN_R).translate([0, 0, BODY_H - 3.2])
             + cyl(NECK_H + 1, NECK_IN_R).translate([0, 0, BODY_H - 0.01]))

# ----------------------------------------------------------------- CAP
cap = (cyl(2.0, R).translate([0, 0, BODY_H])
       + cyl(R_CAP - R, R, R_CAP).translate([0, 0, CONE_Z0])
       + (ellipsoid(R_CAP, R_CAP, CAP_H) ^ cyl(CAP_H + 1, R_CAP + 1)).translate([0, 0, CAP_Z]))

# inside: thread, then a 45 degree cone (prints without supports, saves plastic) up to a small flat ceiling
R_IN = NECK_R + FIT
ceil_top = CAP_Z + CAP_H - CAP_WALL
R_FLAT = max(8.0, R_IN - (ceil_top - CEIL))
cavity = (cyl(NECK_H + LID_GAP + 0.01, R_IN).translate([0, 0, BODY_H - 0.01])
          + thread(R_IN, BODY_H + 0.6, NECK_H - 1.2)
          + cyl(R_IN - R_FLAT, R_IN, R_FLAT).translate([0, 0, CEIL]))

z_entry = CEIL + (R_IN - HOLE_X)          # where the hole axis meets the inner cone
hole = (cyl(60, HOLE_D / 2).translate([HOLE_X, 0, CEIL - 1])
        + cyl(3.0, FUNNEL_R + 1.0, HOLE_D / 2).translate([HOLE_X, 0, z_entry - 1.5]))


def dot_shape(s, fit=0.0, ring=False):
    """Flat disc DOT_DEPTH thick with a low dome on top, built on z=0 along +Z."""
    d = cyl(DOT_DEPTH, s + fit, seg=48)
    if fit == 0.0:
        dome_h = 0.32 * s
        rs = (s * s + dome_h * dome_h) / (2 * dome_h)          # sphere through the disc rim
        d = d + (Manifold.sphere(rs, 64).translate([0, 0, DOT_DEPTH - (rs - dome_h)])
                 ^ cyl(dome_h + 0.01, s + 1, seg=48).translate([0, 0, DOT_DEPTH - 0.005]))
        if ring:
            d = d - cyl(10, HOLE_D / 2 + 0.2, seg=48).translate([0, 0, -1])
    else:
        d = cyl(DOT_DEPTH + 8, s + fit, seg=48)                 # pocket: open upwards
    return d


pockets, dots_assembled, dots_flat = [], [], []
for i, (r, ang, s) in enumerate(DOTS):
    p, n = cap_point(r, ang)
    if i == 0:
        n = np.array([0.0, 0.0, 1.0])     # the ring around the hole lies flat, coaxial with the hole
    pockets.append(orient(dot_shape(s, fit=DOT_FIT), p - DOT_DEPTH * n, n))
    dots_assembled.append(orient(dot_shape(s, ring=i == 0), p - DOT_DEPTH * n, n))
cap = cap - cavity - union(pockets) - hole
dots_assembled = union(dots_assembled)

# dots laid out flat for printing
x = y = 0.0
row_h = 0.0
for i, (_r, _a, s) in enumerate(DOTS):
    if x + 2 * s > 60:
        x, y, row_h = 0.0, y + row_h + 3, 0.0
    dots_flat.append(dot_shape(s, ring=i == 0).translate([x + s, y + s, 0]))
    x += 2 * s + 3
    row_h = max(row_h, 2 * s)
dots_flat = union(dots_flat)


# ----------------------------------------------------------------- EXPORT + REPORT
def to_trimesh(m):
    import trimesh
    mesh = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts), process=True)


def on_bed(m):
    lo, hi = m.bounding_box()[:3], m.bounding_box()[3:]
    return m.translate([105 - (lo[0] + hi[0]) / 2, 105 - (lo[1] + hi[1]) / 2, -lo[2]])


STL = {name: os.path.join(OUT, name + ".stl") for name in ("jar", "cap", "dots")}
tj, tc, td = to_trimesh(on_bed(jar)), to_trimesh(on_bed(cap)), to_trimesh(on_bed(dots_flat))
tj.export(STL["jar"]); tc.export(STL["cap"]); td.export(STL["dots"])

inside_h = CEIL - FLOOR
n_tp = int(math.pi * IN_R ** 2 * 0.80 / (math.pi * (TP_D / 2 + 0.05) ** 2))
total_h = CAP_Z + CAP_H + 0.32 * DOTS[1][2]
print(f"JAR  {2 * R:.1f} x {TOP_NECK:.1f} mm, inner {2 * IN_R:.1f} mm, usable height {inside_h:.1f} mm "
      f"for {TP_L:.0f} mm toothpicks, ~{n_tp} toothpicks  volume {tj.volume / 1000:.0f} cm3  watertight={tj.is_watertight}")
e = tc.extents
print(f"CAP  {e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f} mm  volume {tc.volume / 1000:.0f} cm3  watertight={tc.is_watertight}"
      f"  | flat ceiling {2 * R_FLAT:.0f} mm across, hole {HOLE_D} mm at {HOLE_X:.1f} mm from the axis")
print(f"DOTS {len(DOTS)} pieces, {DOT_DEPTH} mm pockets, {DOT_FIT} mm clearance  watertight={td.is_watertight}")
print(f"ASSEMBLED  {2 * R_CAP:.0f} mm wide, {total_h:.0f} mm high")


# ----------------------------------------------------------------- G-CODE (PrusaSlicer command line)
def generate_gcode(jobs):
    """Slices with the user's presets + print_overrides.ini (a full print preset crashes the 2.9.6 CLI)."""
    import re
    import subprocess
    cfg = os.path.join(os.environ.get("APPDATA", ""), "PrusaSlicer")
    printer = os.path.join(cfg, "printer", ARGS.printer_preset + ".ini")
    overrides = os.path.join(OUT, "print_overrides.ini")
    tot_m = tot_g = 0.0
    for stl, fil, mat, layer, extra in jobs:
        layer = ARGS.layer or layer
        filament = os.path.join(cfg, "filament", fil + ".ini")
        for p in (ARGS.prusaslicer, printer, filament, overrides):
            if not os.path.exists(p):
                sys.exit(f"ERROR: cannot find {p}")
        out = stl[:-4] + f"_{layer:.2f}mm_{mat}.gcode"
        r = subprocess.run([ARGS.prusaslicer, "--load", printer, "--load", filament, "--load", overrides,
                            f"--layer-height={layer}", *extra, "--export-gcode", "--output", out, stl],
                           capture_output=True, text=True)
        if r.returncode != 0 or not os.path.exists(out):
            sys.exit(f"ERROR: PrusaSlicer failed on {os.path.basename(stl)} (exit code {r.returncode})\n"
                     f"{r.stdout[-800:]}{r.stderr[-800:]}")
        txt = open(out, encoding="utf-8", errors="ignore").read()[-200000:]
        t = re.search(r"estimated printing time \(normal mode\) = (.+)", txt)
        g = re.search(r"total filament used \[g\] = ([\d.]+)", txt)
        tstr = t.group(1).strip() if t else "?"
        tot_m += sum(int(n) * {"d": 1440, "h": 60, "m": 1, "s": 1 / 60}[u] for n, u in re.findall(r"(\d+)([dhms])", tstr))
        tot_g += float(g.group(1)) if g else 0.0
        print(f"  G-code {os.path.basename(out)}: {tstr}, {g.group(1) if g else '?'} g")
    print(f"  Total: {int(tot_m // 60)}h{int(tot_m % 60):02d}, {tot_g:.0f} g")


if ARGS.gcode:
    # Straight jar walls look the same at 0.24 mm: thicker layers save time there. The curved cap and the
    # dot domes get 0.16 mm layers (smaller steps). The thick cap needs only 3 perimeters, with its sparse
    # infill printed every 2 layers.
    # Ironing: on every top surface of cap and dots; on the jar only the topmost one (the rest is hidden inside).
    print("Slicing...")
    generate_gcode([(STL["jar"], ARGS.white_filament, "PLA", 0.24, ["--ironing-type=topmost"]),
                    (STL["cap"], ARGS.cap_filament, "PLA", 0.16,
                     ["--ironing-type=top", "--infill-every-layers=2", "--perimeters=3"]),
                    (STL["dots"], ARGS.white_filament, "PLA", 0.16, ["--ironing-type=top"])])

if ARGS.no_preview:
    sys.exit(0)

# ----------------------------------------------------------------- PREVIEW
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

LIGHT = np.array([-0.35, -0.75, 0.6]); LIGHT /= np.linalg.norm(LIGHT)
C_JAR, C_CAP, C_DOT, C_TP = "#efe6d2", "#c8372d", "#faf8f2", "#dcb97c"


def toothpick(x, z0, seg=16):
    t = (cyl(TP_L - 8, TP_D / 2, seg=seg).translate([0, 0, 4]) + cyl(4, 0.15, TP_D / 2, seg)
         + cyl(4, TP_D / 2, 0.15, seg).translate([0, 0, TP_L - 4]))
    return t.translate([x, 0, z0])


def render(ax, meshes, elev, azim, title):
    polys, cols = [], []
    for m, c in meshes:
        base = np.array(matplotlib.colors.to_rgb(c))
        shade = 0.42 + 0.58 * np.clip(m.face_normals @ LIGHT, 0, 1)
        polys.append(m.vertices[m.faces])
        cols.append(np.clip(base[None, :] * shade[:, None], 0, 1))
    ax.add_collection3d(Poly3DCollection(np.vstack(polys), facecolors=np.vstack(cols), edgecolor="none"))
    allv = np.vstack([m.vertices for m, _ in meshes])
    lo, hi = allv.min(0), allv.max(0)
    c, s = (lo + hi) / 2, (hi - lo).max() / 2
    ax.set_xlim(c[0] - s, c[0] + s); ax.set_ylim(c[1] - s, c[1] + s); ax.set_zlim(lo[2], lo[2] + 2 * s)
    ax.set_box_aspect((1, 1, 1)); ax.view_init(elev=elev, azim=azim); ax.set_axis_off()
    ax.set_title(title, fontsize=12)


def section(ax, parts, title):
    for m, c in parts:
        cs = m.rotate([90, 0, 0]).slice(0.0)
        verts, codes = [], []
        for loop in cs.to_polygons():
            loop = np.asarray(loop)
            pts = np.column_stack([loop[:, 0], -loop[:, 1]])
            verts += list(pts) + [pts[0]]
            codes += [Path.MOVETO] + [Path.LINETO] * (len(pts) - 1) + [Path.CLOSEPOLY]
        if verts:
            ax.add_patch(PathPatch(Path(verts, codes), facecolor=c, edgecolor="#444", linewidth=0.6))
    ax.autoscale(); ax.set_aspect("equal"); ax.grid(alpha=0.3)
    ax.set_xlabel("mm"); ax.set_title(title, fontsize=12)


p_hole, _ = cap_point(HOLE_X, 0)
tp_out = to_trimesh(toothpick(HOLE_X, p_hole[2] + 20 - TP_L))
asm = [(to_trimesh(jar), C_JAR), (to_trimesh(cap), C_CAP), (to_trimesh(dots_assembled), C_DOT), (tp_out, C_TP)]

fig = plt.figure(figsize=(24, 7), dpi=100)
fig.suptitle(f"Mushroom toothpick jar - {2 * R_CAP:.0f} x {total_h:.0f} mm, ~{n_tp} toothpicks", fontsize=15)
render(fig.add_subplot(1, 4, 1, projection="3d"), asm, 18, -70, "Front")
render(fig.add_subplot(1, 4, 2, projection="3d"), asm, 42, -20, "Hole side (toothpick coming out)")
render(fig.add_subplot(1, 4, 3, projection="3d"),
       [(to_trimesh(jar.translate([-R_CAP - 8, 0, 0])), C_JAR),
        (to_trimesh(cap.rotate([180, 0, 0]).translate([R_CAP + 8, 0, CAP_Z + CAP_H + BODY_H])), C_CAP),
        (to_trimesh(dots_flat.translate([-30, -R_CAP - 40, 0])), C_DOT)],
       30, -60, "Parts: jar, cap (seen from below), dots")
ax = fig.add_subplot(1, 4, 4)
picks = [cyl(TP_L, TP_D / 2, seg=8).translate([x, 0, FLOOR + 0.3]) for x in np.arange(-IN_R + 2.5, IN_R - 2, 2.6)]
section(ax, [(jar, C_JAR), (cap, C_CAP), (dots_assembled, C_DOT)] + [(p, C_TP) for p in picks],
        f"Section: usable height {inside_h:.1f} mm for {TP_L:.0f} mm toothpicks")
plt.tight_layout()
plt.savefig(os.path.join(OUT, "preview.png"))
print("done ->", OUT)
