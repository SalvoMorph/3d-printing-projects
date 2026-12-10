"""
Mushroom toothpick jar - parametric model.

A jar that holds ~550 toothpicks standing up, closed by a screw-on mushroom-cap lid.
A fixed hole through one of the cap's dots lets one toothpick out at a time: tip the jar towards it.

Generates:
  jar.stl          -> the jar ("stem") with an external thread and a 45 degree seating chamfer at the rim (upright, no supports)
  cap.stl          -> the mushroom cap: internal thread, 45 degree underside, dispensing hole (print upright,
                      rim on the bed, no supports)
  dots.stl         -> the white dots, flat side down, to glue into the shallow pockets of the cap
                      (the ring-shaped one goes around the hole)
  thread_test.stl  -> top of the jar neck + bottom ring of the cap: print it first to check the thread fit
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
from manifold3d import Manifold, Mesh

OUT = os.path.dirname(os.path.abspath(__file__))
SEG = 96


def _args():
    import argparse
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--inner-diameter", type=float, default=55.2, help="jar inner diameter, mm (default: 55.2)")
    p.add_argument("--toothpick-length", type=float, default=65.0, help="toothpick length, mm (default: 65)")
    p.add_argument("--hole", type=float, default=4.5, help="dispensing hole diameter, mm (default: 4.5)")
    p.add_argument("--fit", type=float, default=0.5,
                   help="radial clearance of the cap thread, mm (default: 0.5 = 0.35 mm on the 45 degree flanks)")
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
TOP_NECK = FLOOR + TP_L + 2.5   # jar height: usable inner height = toothpick + 2.5 mm, straight walls up to the top
# Thread: single-start, right-handed (clockwise to close), trapezoidal with 45 degree flanks, so both the
# jar and the cap print upright without supports. It is cut on the outside of the full-width jar wall (no
# narrower neck), so every toothpick stands straight up to the rim. Its ends fade out over LEAD mm: a gentle
# lead-in that helps the cap find the thread and leaves no thin, sharp thread start that could snap off.
PITCH = 4.0
THREAD_D = 1.4                  # thread depth (radial)
LEAD = 2.0
NECK_H = 14.0                   # threaded part of the jar, covered by the cap
BODY_H = TOP_NECK - NECK_H      # where the thread zone starts (and the cap rim ends)
FIT = ARGS.fit
R_OPEN = R + FIT + THREAD_D     # cap radius at the root of its thread
R_RIM = R_OPEN + 2.2            # outer radius of the cap rim
# Stop: the jar rim has a 45 degree outer chamfer that seats in the 45 degree cone inside the cap. Tightening
# presses two cone surfaces together (self-centring, load spread over a ring) instead of loading the thread.
RIM_CH = 1.5
CEIL = TOP_NECK - RIM_CH - (R_OPEN - R)   # where the cap's inner cone starts, at radius R_OPEN
HOLE_D = ARGS.hole
FUNNEL_R = HOLE_D / 2 + 2.0
HOLE_X = IN_R - FUNNEL_R - 0.4  # hole position: as far out as the funnel allows

R_CAP, CAP_H = R + 10.0, 26.0   # mushroom cap radius and dome height
CAP_WALL = 7.0                  # minimum thickness of the dome above the inner cone
DOT_DEPTH = 1.2                 # depth of the dot pockets = thickness of the dot base
DOT_FIT = 0.15                  # radial clearance between dot and pocket

CONE_Z0 = BODY_H + 2.0
CAP_Z = CONE_Z0 + (R_CAP - R_RIM)   # 45 degree underside up to the rim of the cap

# dots: (distance from the axis, angle in radians, radius). The first one is the ring around the hole.
DOTS = [(HOLE_X, 0.0, 5.0), (0, 0, 6.0), (17, 2.1, 4.5), (19, 4.0, 5.5), (28, 1.1, 4.0),
        (29, 3.1, 4.2), (30, 5.0, 4.5), (11, 4.4, 3.5), (33, 2.2, 3.5), (31, -0.6, 3.6),
        (12, 1.2, 3.2), (24, -1.9, 3.8)]


# ----------------------------------------------------------------- HELPERS
def cyl(h, r, r2=None, seg=SEG):
    return Manifold.cylinder(h, r, r if r2 is None else r2, seg)


def thread_profile(theta, z):
    """Height (0..1) of the jar thread at angle theta and height z: trapezoid, 45 degree flanks."""
    flat = PITCH / 2 - THREAD_D                         # width of the crest and of the root
    s = np.mod(z - PITCH * theta / (2 * np.pi), PITCH)   # right-handed helix
    return np.clip(np.minimum((s - flat) / THREAD_D, (PITCH - s) / THREAD_D), 0.0, 1.0)


def fade(z, z0, z1):
    """0 outside [z0, z1], ramping linearly to 1 over LEAD mm at both ends."""
    return np.clip(np.minimum(z - z0, z1 - z) / LEAD, 0.0, 1.0)


def radial_solid(z0, z1, rfun, nt=360, dz=0.1):
    """Closed solid between z0 and z1 whose radius at (theta, z) is rfun(theta, z)."""
    nz = int(round((z1 - z0) / dz)) + 1
    th, zz = np.meshgrid(np.linspace(0, 2 * np.pi, nt, endpoint=False), np.linspace(z0, z1, nz))
    rr = rfun(th, zz)
    v = np.stack([rr * np.cos(th), rr * np.sin(th), zz], -1).reshape(-1, 3)
    v = np.vstack([v, [[0, 0, z0], [0, 0, z1]]])
    idx = np.arange(nz * nt).reshape(nz, nt)
    a, b = idx[:-1], np.roll(idx[:-1], -1, 1)
    c, d = idx[1:], np.roll(idx[1:], -1, 1)
    bot, top = nz * nt, nz * nt + 1
    tris = np.vstack([np.stack([a, b, d], -1).reshape(-1, 3), np.stack([a, d, c], -1).reshape(-1, 3),
                      np.stack([np.full(nt, bot), np.roll(idx[0], -1), idx[0]], -1),
                      np.stack([np.full(nt, top), idx[-1], np.roll(idx[-1], -1)], -1)])
    m = Manifold(Mesh(vert_properties=v.astype(np.float32), tri_verts=tris.astype(np.uint32)))
    assert m.status().name == "NoError", m.status()
    return m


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
JAR_T0, JAR_T1 = BODY_H + 0.5, CEIL       # jar thread zone (fades out at both ends, below the rim chamfer)
thread_zone = radial_solid(BODY_H - 0.5, TOP_NECK - RIM_CH,
                           lambda t, z: R + THREAD_D * thread_profile(t, z) * fade(z, JAR_T0, JAR_T1))
jar = (cyl(BODY_H, R) + thread_zone + cyl(RIM_CH, R, R - RIM_CH).translate([0, 0, TOP_NECK - RIM_CH])
       - cyl(TOP_NECK, IN_R).translate([0, 0, FLOOR]))

# ----------------------------------------------------------------- CAP
cap = (cyl(2.0, R_RIM).translate([0, 0, BODY_H])
       + cyl(R_CAP - R_RIM, R_RIM, R_CAP).translate([0, 0, CONE_Z0])
       + (ellipsoid(R_CAP, R_CAP, CAP_H) ^ cyl(CAP_H + 1, R_CAP + 1)).translate([0, 0, CAP_Z]))

# inside: thread, then a 45 degree cone (the seat for the jar rim; prints without supports, saves plastic)
# up to a small flat ceiling. The cap thread is the jar thread pushed out by FIT everywhere, so the two never
# touch at any point of the screw path; its ridges fade out at both ends too, and the rim has a lead-in chamfer.
CAP_T0, CAP_T1 = BODY_H, CEIL
R_IN = R_OPEN
ceil_top = CAP_Z + CAP_H - CAP_WALL
R_FLAT = max(8.0, R_IN - (ceil_top - CEIL))
cavity = (radial_solid(BODY_H - 0.01, CEIL + 0.001,
                       lambda t, z: R_OPEN - THREAD_D * (1 - thread_profile(t, z)) * fade(z, CAP_T0, CAP_T1))
          + cyl(0.6, R_OPEN + 0.6, R_OPEN).translate([0, 0, BODY_H - 0.02])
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


# thread test: the top of the jar neck and the bottom ring of the cap, side by side (~20 g, under an hour).
# Print it first: if the ring does not screw on smoothly, regenerate with a larger --fit.
test_neck = (jar ^ cyl(TOP_NECK - BODY_H + 4, R + 1).translate([0, 0, BODY_H - 3])).translate([0, 0, -(BODY_H - 3)])
test_ring = (cap ^ cyl(TOP_NECK - BODY_H, R_RIM + 1.5).translate([0, 0, BODY_H])).translate([0, 0, -BODY_H])
thread_test = test_neck.translate([-R - 6, 0, 0]) + test_ring.translate([R_RIM + 6, 0, 0])

STL = {name: os.path.join(OUT, name + ".stl") for name in ("jar", "cap", "dots", "thread_test")}
tj, tc, td = to_trimesh(on_bed(jar)), to_trimesh(on_bed(cap)), to_trimesh(on_bed(dots_flat))
tj.export(STL["jar"]); tc.export(STL["cap"]); td.export(STL["dots"])
to_trimesh(on_bed(thread_test)).export(STL["thread_test"])

inside_h = TOP_NECK - FLOOR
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
                    (STL["dots"], ARGS.white_filament, "PLA", 0.16, ["--ironing-type=top"]),
                    (STL["thread_test"], ARGS.white_filament, "PLA", 0.20, ["--ironing=0"])])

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
