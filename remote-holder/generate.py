"""
Remote holder + Xbox controller stand - parametric model.

Generates:
  box.stl          -> block with 3 tilted slots + socket for the stand (print upright, no supports)
  stand.stl        -> post with an arm for the controller (print lying on its side, no supports)
  ballast_lids.stl -> snap-in lids (one per channel) that close the ballast under the box
  preview.png

Usage:  python generate.py      (requires: pip install manifold3d trimesh matplotlib numpy)
All dimensions are in mm. Change the parameters below and run it again.
"""
import math
import os

import numpy as np
from manifold3d import CrossSection, JoinType, Manifold

OUT = os.path.dirname(os.path.abspath(__file__))
SEG = 64  # curve resolution

# ----------------------------------------------------------------- PARAMETERS
# Remotes: (name, slot width, slot thickness, vertical slot depth, tilt in degrees,
#           actual remote size W x T x H, weight g)  - slot sizes already include the clearance.
SLOTS = [
    ("Philips 55POS9002", 53.0, 41.5, 58.0,  8.0, (50, 40, 220), 210),  # clearance reduced to 1.5 mm
    ("Samsung soundbar",  43.0, 30.0, 50.0, 12.0, (40, 25, 140),  90),  # estimated weight
    ("Apple Siri alu",    38.0, 12.0, 50.0, 12.0, (35, 9.3, 136), 63),
]
# AirPods 3 pocket (case 54.4 x 21.4 x 46.4 mm): in front of the Apple remote, in the same column
AIRPODS_IN = "Apple Siri alu"
AIRPODS_W, AIRPODS_T, AIRPODS_DEPTH = 57.0, 24.0, 24.0
AIRPODS_R = 10.0             # pocket corner radius (the case is very rounded)
AIRPODS_CABLE = True         # hole for the Lightning/USB-C plug + channel under the box towards the back
CABLE_HOLE = (12.0, 8.0)     # plug hole (width x thickness)
CABLE_GROOVE = (6.0, 4.5)    # cable groove in the bottom (width x depth)
WALL = 5.0           # walls between slots and side walls
H = 76.0             # box height (includes room for the ballast channels)
D = 70.0             # box depth
R_CORNER = 12.0      # corner radius (top view)
R_TOP = 4.0          # top edge fillet
LEAD = 1.6           # lead-in chamfer at the slot openings
FEET_D, FEET_H = 10.5, 1.0   # recesses for adhesive rubber feet (10 mm)
FEET_INSET = 8.0             # feet centre from the edge: the closer to the edge, the more stable the box

# Ballast: channels open at the bottom (45 degree roof, they print without supports),
# to be filled with steel shot/washers and closed with the snap-in lids.
BALLAST = True
CH_W, CH_RIB = 10.0, 4.0     # channel width, rib between channels
LID_LEDGE = 1.0             # ledge for the lid of each channel
CH_STRAIGHT = 5.5            # minimum straight (vertical) part of the channel (above the lid seat)
CH_STRAIGHT_MAX = 16.0       # where there is room above, the channel rises up to this value
CH_CLEAR = 3.0               # minimum wall between channels and slots
LID_T, LID_FIT = 1.6, 0.15   # lid thickness, clearance per side
STEEL_FILL = 7.85 * 0.60     # g/cm3: steel shot (~60% packing)

# Stand (2D profile, extruded by STAND_T)
POST_W = 18.0        # post width (along the box X axis)
STAND_T = 28.0       # post thickness = width of the arm that fits between the grips
SOCKET_DEPTH = 44.5  # depth of the socket in the box
TENON = 44.0         # tenon length
FIT = 0.25           # clearance per side between tenon and socket
ARM_LEN = 52.0       # arm reach beyond the post
ARM_TH = 13.0        # arm thickness
LIP = 7.0            # lip at the end of the arm
ARM_TOP_Y = 90.0     # height of the arm top in the profile (from the tenon bottom)
R_STAND = 2.5        # stand edge fillet


# ----------------------------------------------------------------- HELPERS
def rounded_rect(w, d, r):
    r = min(r, w / 2 - 0.01, d / 2 - 0.01)
    return CrossSection.square([w - 2 * r, d - 2 * r]).translate([r, r]).offset(
        r, JoinType.Round, quality=SEG)


def filleted_extrude(cs, height, r_top, r_top_bottom=0.0, chamfer_bottom=0.6, steps=16):
    """Extrude cs with an r_top fillet on the top edge (and optionally on the bottom edge)."""
    parts = []
    z_lo = 0.0
    if r_top_bottom > 0:
        prev_z = 0.0
        rb = r_top_bottom
        for k in range(1, steps + 1):
            # layer from prev_z to z, inset taken at the lower height (narrower shape)
            z = rb * math.sin(math.radians(90 * k / steps))
            inset = rb - math.sqrt(max(rb * rb - (rb - prev_z) ** 2, 0.0))
            inset = min(inset, rb * 0.9)
            parts.append(Manifold.extrude(cs.offset(-inset, JoinType.Round, quality=SEG),
                                          z - prev_z).translate([0, 0, prev_z]))
            prev_z = z
        z_lo = r_top_bottom
    elif chamfer_bottom > 0:
        parts.append(Manifold.extrude(cs.offset(-chamfer_bottom, JoinType.Round, quality=SEG),
                                      chamfer_bottom))
        z_lo = chamfer_bottom
    z_hi = height - r_top
    parts.append(Manifold.extrude(cs, z_hi - z_lo).translate([0, 0, z_lo]))
    prev_z = z_hi
    for k in range(1, steps + 1):
        th = math.radians(90 * k / steps)
        z = z_hi + r_top * math.sin(th)
        inset = r_top * (1 - math.cos(th))
        parts.append(Manifold.extrude(cs.offset(-inset, JoinType.Round, quality=SEG),
                                      z - prev_z).translate([0, 0, prev_z]))
        prev_z = z
    out = parts[0]
    for p in parts[1:]:
        out = out + p
    return out


def arc(cx, cy, r, a0, a1, n=24):
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# ----------------------------------------------------------------- BOX
socket_w = POST_W + 2 * FIT
socket_d = STAND_T + 2 * FIT
def col_width(s):
    return max(s[1], AIRPODS_W) if s[0] == AIRPODS_IN else s[1]


W = WALL + sum(col_width(s) + WALL for s in SLOTS) + socket_w + WALL

box = filleted_extrude(rounded_rect(W, D, R_CORNER), H, R_TOP)

slot_info = []
airpods_info = None
x = WALL
AP_Y0 = 6.0  # front wall of the AirPods pocket
pockets_all = []
for name, sw, st, depth, tilt, _real, _mass in SLOTS:
    a = math.radians(tilt)
    cw = col_width((name, sw))
    L = depth / math.cos(a) + 20  # length along the axis (sticks out above the box)
    # centre of the opening: centred in the range allowed by the walls
    y_min = 3.5 + (depth / math.cos(a)) * math.sin(a) + (st / 2) * math.cos(a)
    y_max = D - 3.5 - (st / 2) * math.cos(a)
    if name == AIRPODS_IN:
        # the front face of the slot must stay 3.5 mm behind the AirPods pocket
        ap_back = AP_Y0 + AIRPODS_T
        y_min = max(y_min, ap_back + 3.5 + AIRPODS_DEPTH * math.tan(a) + st / (2 * math.cos(a)))
        yc = y_min + 0.3 * (y_max - y_min)
    else:
        yc = (y_min + y_max) / 2
    if y_min > y_max:
        raise SystemExit(f"Slot {name}: box is not deep enough (D={D})")
    xc = x + cw / 2
    if name == AIRPODS_IN:
        ap_cs = rounded_rect(AIRPODS_W, AIRPODS_T, AIRPODS_R)
        ap = Manifold.extrude(ap_cs, AIRPODS_DEPTH + 10).translate([xc - AIRPODS_W / 2, AP_Y0, H - AIRPODS_DEPTH])
        ap_lead = Manifold.extrude(ap_cs.translate([-AIRPODS_W / 2, -AIRPODS_T / 2]), 1.21,
                                   scale_top=((AIRPODS_W + 2.4) / AIRPODS_W, (AIRPODS_T + 2.4) / AIRPODS_T)) \
            .translate([xc, AP_Y0 + AIRPODS_T / 2, H - 1.2])
        # finger notch at the front
        notch = Manifold.cylinder(AP_Y0 + 2, 13.0, quality=SEG).rotate([-90, 0, 0]) \
            .translate([xc, -1, H + 3])
        box = box - ap - ap_lead - notch
        if AIRPODS_CABLE:
            hw, ht = CABLE_HOLE
            hole = Manifold.extrude(rounded_rect(hw, ht, 2.0), H).translate(
                [xc - hw / 2, AP_Y0 + AIRPODS_T / 2 - ht / 2, -1])
            gw, gd = CABLE_GROOVE
            groove = Manifold.cube([gw, D, gd]).translate([xc - gw / 2, AP_Y0 + AIRPODS_T / 2, -1])
            box = box - hole - groove
        airpods_info = (xc, AP_Y0, H - AIRPODS_DEPTH)
        pockets_all.append(ap)
        if AIRPODS_CABLE:
            pockets_all.append(hole)
    pocket_cs = rounded_rect(sw, st, 2.5).translate([-sw / 2, -st / 2])
    pocket = Manifold.extrude(pocket_cs, L).translate([0, 0, -depth / math.cos(a)])
    # lead-in chamfer: truncated pyramid at the opening
    lead = Manifold.extrude(pocket_cs, LEAD * 2 + 0.01,
                            scale_top=((sw + 2 * LEAD * 2) / sw, (st + 2 * LEAD * 2) / st)) \
        .translate([0, 0, -LEAD * 2])
    # above the lead-in the section stays at full size (avoids small steps on the back edge)
    lead_top = Manifold.extrude(pocket_cs.scale(((sw + 4 * LEAD) / sw, (st + 4 * LEAD) / st)), 20)
    pocket = pocket + lead + lead_top
    # rotate around the opening: the top leans towards the back (+Y)
    pocket = pocket.rotate([-tilt, 0, 0]).translate([xc, yc, H])
    box = box - pocket
    pockets_all.append(pocket)
    floor = H - depth - (st / 2) * math.sin(a)
    slot_info.append((name, xc, sw, st, depth, yc, floor, _real, tilt, _mass))
    x += cw + WALL

socket_x0 = x
socket = Manifold.cube([socket_w, socket_d, SOCKET_DEPTH + 1]).translate(
    [socket_x0, D / 2 - socket_d / 2, H - SOCKET_DEPTH])
# small chamfer at the socket opening
socket_lead = Manifold.extrude(CrossSection.square([socket_w, socket_d], center=True), 1.21,
                               scale_top=((socket_w + 2.4) / socket_w, (socket_d + 2.4) / socket_d)) \
    .translate([socket_x0 + socket_w / 2, D / 2, H - 1.2])
box = box - socket - socket_lead

# feet recesses
for fx in (FEET_INSET, W - FEET_INSET):
    for fy in (FEET_INSET, D - FEET_INSET):
        box = box - Manifold.cylinder(FEET_H + 0.01, FEET_D / 2, quality=SEG) \
            .translate([fx, fy, -0.01])

# ballast
ballast_cavity = None
lids = []
ballast_cm3 = 0.0
if BALLAST:
    x_lo, x_hi = FEET_INSET + FEET_D / 2 + 2.5, W - FEET_INSET - FEET_D / 2 - 2.5   # clear of the feet
    pk_all = pockets_all[0]
    for q in pockets_all[1:]:
        pk_all = pk_all + q
    pk_all = pk_all + socket
    y_lo, y_hi = 5.0, D - 5.0
    regions = [(x_lo, x_hi)]
    if AIRPODS_CABLE and airpods_info:
        cx = airpods_info[0]
        regions = [(x_lo, cx - CABLE_HOLE[0] / 2 - 5.0), (cx + CABLE_HOLE[0] / 2 + 5.0, x_hi)]
    # channel profile (x, z): rectangle + 45 degree roof
    roof = CH_W / 2

    def channel(cxi, hs):
        prof = CrossSection([[(-CH_W / 2, 0), (CH_W / 2, 0), (CH_W / 2, LID_T + hs),
                              (0, LID_T + hs + roof), (-CH_W / 2, LID_T + hs)]])
        # profile extruded along z, then rotated: z -> -y, y(profile) -> z
        return Manifold.extrude(prof, ch_len).rotate([90, 0, 0]).translate([cxi, y_lo + ch_len, -0.01])

    ch_len = y_hi - y_lo
    cav = []
    for rx0, rx1 in regions:
        n = int((rx1 - rx0 + CH_RIB) // (CH_W + CH_RIB))
        if n < 1:
            continue
        span = n * CH_W + (n - 1) * CH_RIB
        x0 = rx0 + ((rx1 - rx0) - span) / 2
        for i in range(n):
            cxi = x0 + CH_W / 2 + i * (CH_W + CH_RIB)
            hs = CH_STRAIGHT_MAX
            while hs > CH_STRAIGHT and channel(cxi, hs).min_gap(pk_all, 10.0) < CH_CLEAR:
                hs -= 0.5
            cav.append(channel(cxi, hs))
            # lid seat: one per channel, 1 mm wider (1 mm overhang, no long bridges)
            seat_cs = rounded_rect(CH_W + 2 * LID_LEDGE, ch_len + 2 * LID_LEDGE, 1.5)
            cav.append(Manifold.extrude(seat_cs, LID_T + 0.01).translate(
                [cxi - CH_W / 2 - LID_LEDGE, y_lo - LID_LEDGE, -0.01]))
            lid_cs = rounded_rect(CH_W + 2 * LID_LEDGE - 2 * LID_FIT, ch_len + 2 * LID_LEDGE - 2 * LID_FIT, 1.5)
            lids.append(Manifold.extrude(lid_cs, LID_T - 0.1))
    ballast_cavity = cav[0]
    for c in cav[1:]:
        ballast_cavity = ballast_cavity + c
    box = box - ballast_cavity
    seat_vol = sum((m.volume() for m in lids), 0.0)
    ballast_cm3 = (ballast_cavity.volume() - seat_vol) / 1000

# ----------------------------------------------------------------- STAND (2D profile)
y_arm_bot = ARM_TOP_Y - ARM_TH
r_in = 14.0
r_out = 10.0
x_tip = POST_W + ARM_LEN
pts = [(0, 0), (POST_W, 0), (POST_W, y_arm_bot - r_in)]
pts += arc(POST_W + r_in, y_arm_bot - r_in, r_in, 180, 90)[1:]
pts += [(x_tip, y_arm_bot), (x_tip, ARM_TOP_Y + LIP), (x_tip - 8, ARM_TOP_Y + LIP),
        (x_tip - 8, ARM_TOP_Y), (r_out, ARM_TOP_Y)]
pts += arc(r_out, ARM_TOP_Y - r_out, r_out, 90, 180)[1:]
profile = CrossSection([pts])
# round all remaining corners (convex and concave)
rr = R_STAND
profile = profile.offset(-rr, JoinType.Round, quality=SEG).offset(rr, JoinType.Round, quality=SEG)
profile = profile.offset(1.5, JoinType.Round, quality=SEG).offset(-1.5, JoinType.Round, quality=SEG)
# the tenon must stay a full rectangle: restore its vertical edges
profile = profile + CrossSection.square([POST_W, TENON - 2]).translate([0, 2])
profile = profile + CrossSection.square([POST_W - 2, 2]).translate([1, 0])

stand_flat = filleted_extrude(profile, STAND_T, R_STAND, r_top_bottom=R_STAND, chamfer_bottom=0)


# ----------------------------------------------------------------- EXPORT
def to_trimesh(m):
    import trimesh
    mesh = m.to_mesh()
    v = np.asarray(mesh.vert_properties)[:, :3]
    f = np.asarray(mesh.tri_verts)
    return trimesh.Trimesh(vertices=v, faces=f, process=True)


tb = to_trimesh(box)
ts = to_trimesh(stand_flat)
tb.export(os.path.join(OUT, "box.stl"))
ts.export(os.path.join(OUT, "stand.stl"))
if lids:
    # lids laid out side by side on the bed
    lids_plate = lids[0]
    for i, l in enumerate(lids[1:], start=1):
        lids_plate = lids_plate + l.translate([i * (CH_W + 2 * LID_LEDGE + 4), 0, 0])
    to_trimesh(lids_plate).export(os.path.join(OUT, "ballast_lids.stl"))

# ----------------------------------------------------------------- REPORT
print(f"BOX   {W:.1f} x {D:.1f} x {H:.1f} mm  volume {tb.volume / 1000:.0f} cm3  watertight={tb.is_watertight}")
e = ts.extents
print(f"STAND {e[0]:.1f} x {e[1]:.1f} x {e[2]:.1f} mm (lying flat)  volume {ts.volume / 1000:.0f} cm3  watertight={ts.is_watertight}")
for name, xc, sw, st, depth, yc, floor, _r, tilt, _m in slot_info:
    a = math.radians(tilt)
    front = yc - (depth / math.cos(a)) * math.sin(a) - (st / 2) * math.cos(a)
    back = D - (yc + (st / 2) * math.cos(a))
    print(f"  slot {name:18s} {sw:.1f} x {st:.1f}  depth {depth:.0f}  front wall {front:.1f}  back wall {back:.1f}  floor {floor:.1f}")
    if name == AIRPODS_IN:
        gap = (yc - AIRPODS_DEPTH * math.tan(a) - st / (2 * math.cos(a))) - (AP_Y0 + AIRPODS_T)
        print(f"  AirPods pocket {AIRPODS_W} x {AIRPODS_T} depth {AIRPODS_DEPTH}  front wall {AP_Y0}  wall to Apple slot {gap:.1f}")
print(f"  stand socket {socket_w:.2f} x {socket_d:.2f} depth {SOCKET_DEPTH}  tenon {POST_W} x {STAND_T} x {TENON}")
arm_top_table = H - SOCKET_DEPTH + ARM_TOP_Y
print(f"  arm top {arm_top_table:.1f} mm above the desk, reaching {ARM_LEN} mm beyond the post")

# minimum distance between ballast channels and slots/pockets
if ballast_cavity is not None:
    pk = pockets_all[0]
    for q in pockets_all[1:]:
        pk = pk + q
    gap = ballast_cavity.min_gap(pk, 20.0)
    print(f"  ballast: {ballast_cm3:.0f} cm3 -> ~{ballast_cm3 * STEEL_FILL:.0f} g of steel shot;"
          f" minimum distance from slots {gap:.1f} mm; lids {len(lids)}")

# ---- backward stability: horizontal push on the tip of the Philips remote that tips the box over
box_mass = (tb.area / 100 * 0.12 + (tb.volume / 1000 - tb.area / 100 * 0.12) * 0.15) * 1.24
box_com_y = tb.center_mass[1]
y_pivot = D - FEET_INSET  # rear feet line (worst case: foot centre)
ph = slot_info[0]
name, xc, sw, st, depth, yc, floor, (rw, rt, rh), tilt, pm = ph
t_eff = math.radians(tilt) + math.atan((st - rt) / depth)
yb = yc - (depth / math.cos(math.radians(tilt))) * math.sin(math.radians(tilt))
p_com_y = yb + rh / 2 * math.sin(t_eff)
tip_z = (H - depth) + rh * math.cos(t_eff)


def push(extra_mass, extra_y):
    m_rest = box_mass * (y_pivot - box_com_y) + pm * (y_pivot - p_com_y) + extra_mass * (y_pivot - extra_y)
    return m_rest / tip_z


print(f"STABILITY  box ~{box_mass:.0f} g, Philips remote tilted up to {math.degrees(t_eff):.1f} degrees, tip at {tip_z:.0f} mm")
print(f"  push on the Philips remote tip to tip the box over: without ballast {push(0, 0):.0f} g"
      f"  |  with ballast ({ballast_cm3 * STEEL_FILL:.0f} g) {push(ballast_cm3 * STEEL_FILL, D / 2):.0f} g")
print(f"  for comparison, the earlier design (12 degrees, 3 mm clearance, feet at 12 mm, no ballast): ~30 g")

# ----------------------------------------------------------------- PREVIEW
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

stand_asm = stand_flat.rotate([90, 0, 0]).translate([socket_x0 + FIT, D / 2 + STAND_T / 2, H - SOCKET_DEPTH])
tsa = to_trimesh(stand_asm)


def ghost(w, d, h, tilt=0.0):
    return Manifold.cube([w, d, h]).translate([-w / 2, -d / 2, 0]).rotate([-tilt, 0, 0])


ghosts = []
for name, xc, sw, st, depth, yc, floor, (rw, rt, rh), tilt, _m in slot_info:
    a = math.radians(tilt)
    g = ghost(rw, rt, rh, tilt).translate([xc, yc - (depth / math.cos(a)) * math.sin(a) * 0.98,
                                           H - depth + 0.5])
    ghosts.append(to_trimesh(g))
if airpods_info:
    axc, ay0, az0 = airpods_info
    case = Manifold.extrude(rounded_rect(54.4, 21.4, 9.5), 46.4).translate([axc - 27.2, ay0 + 1.3, az0])
    ghosts.append(to_trimesh(case))
# Xbox controller (envelope ~153 x 104 x 61), hung on the arm by the gap between the grips
px = socket_x0 + FIT + POST_W
ctrl = Manifold.cube([58, 153, 104]).translate([px + 3, D / 2 - 76.5, arm_top_table - 45])
notch = Manifold.cube([70, 46, 47]).translate([px - 5, D / 2 - 23, arm_top_table - 47])
ghosts.append(to_trimesh(ctrl - notch))

LIGHT = np.array([-0.35, -0.75, 0.6]); LIGHT /= np.linalg.norm(LIGHT)


def render(ax, meshes, elev, azim, title):
    """All faces in ONE collection, so matplotlib's painter's sort stays consistent."""
    polys, cols = [], []
    for m, c, al in meshes:
        base = np.array(matplotlib.colors.to_rgb(c))
        shade = 0.45 + 0.55 * np.clip(m.face_normals @ LIGHT, 0, 1) if al == 1.0 else np.ones(len(m.faces))
        rgb = np.clip(base[None, :] * shade[:, None], 0, 1)
        polys.append(m.vertices[m.faces])
        cols.append(np.hstack([rgb, np.full((len(m.faces), 1), al)]))
    pc = Poly3DCollection(np.vstack(polys), facecolors=np.vstack(cols), edgecolor="none")
    ax.add_collection3d(pc)
    allv = np.vstack([m.vertices for m, _, _ in meshes])
    lo, hi = allv.min(0), allv.max(0)
    c = (lo + hi) / 2
    s = (hi - lo).max() / 2
    ax.set_xlim(c[0] - s, c[0] + s); ax.set_ylim(c[1] - s, c[1] + s); ax.set_zlim(lo[2], lo[2] + 2 * s)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    ax.set_title(title, fontsize=11)


fig = plt.figure(figsize=(18, 6.5), dpi=110)
render(fig.add_subplot(1, 3, 1, projection="3d"),
       [(tb, "#e4ded5", 1.0), (tsa, "#2f2f2f", 1.0)] + [(g, "#4f86d1", 0.16) for g in ghosts],
       20, -58, "Assembled (remotes and controller shown transparent)")
render(fig.add_subplot(1, 3, 2, projection="3d"),
       [(tb, "#e4ded5", 1.0), (tsa, "#2f2f2f", 1.0)], 38, -62, "Box + stand")
# vertical section through the centre of the AirPods / Apple remote column
ax = fig.add_subplot(1, 3, 3)
name, xc, sw, st, depth, yc, floor, _r, _t, _m = next(si for si in slot_info if si[0] == AIRPODS_IN)
sec = tb.section(plane_origin=[xc, 0, 0], plane_normal=[1, 0, 0])
for ent in sec.discrete:
    ax.fill(ent[:, 1], ent[:, 2], color="#cfc8bd", edgecolor="#555", linewidth=0.8)
ax.set_aspect("equal"); ax.set_xlabel("depth Y (mm)"); ax.set_ylabel("Z (mm)")
ax.set_title(f"Section: AirPods pocket (front) + {name} slot", fontsize=11)
ax.grid(alpha=0.3)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "preview.png"))
print("done ->", OUT)
