"""Linear Advance (M900 K) calibration pattern for Marlin, written straight to G-code.

One line per K value, front to back. Each line is printed slow - fast - slow, so
the pressure changes at the two speed steps show whether K is too low or too high.
The front line is the first K; a long tick on the left marks every fifth line.

  python generate.py                      # PLA, K 0.0 to 1.5 in steps of 0.1
  python generate.py --hotend 240 --bed 75 --k-end 2.0   # e.g. PETG
"""
import argparse
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--k-start", type=float, default=0.0, help="first K value (front line)")
p.add_argument("--k-end", type=float, default=1.5, help="last K value (back line)")
p.add_argument("--k-step", type=float, default=0.1, help="K increment between lines")
p.add_argument("--hotend", type=int, default=210, help="nozzle temperature, C")
p.add_argument("--bed", type=int, default=65, help="bed temperature, C")
p.add_argument("--slow", type=float, default=20, help="slow speed, mm/s")
p.add_argument("--fast", type=float, default=70, help="fast speed, mm/s")
p.add_argument("--layer", type=float, default=0.2, help="layer height, mm")
p.add_argument("--width", type=float, default=0.5, help="extrusion width, mm")
p.add_argument("--spacing", type=float, default=6, help="distance between lines, mm")
p.add_argument("--retract", type=float, default=4.4, help="retraction length, mm")
p.add_argument("--retract-speed", type=float, default=40, help="retraction speed, mm/s")
p.add_argument("--accel", type=int, default=1250, help="print acceleration, mm/s2")
p.add_argument("--bed-size", type=float, default=210, help="side of the square bed, mm")
p.add_argument("--filament", type=float, default=1.75, help="filament diameter, mm")
p.add_argument("--flow", type=float, default=1.0, help="extrusion multiplier, as in the filament preset")
p.add_argument("--output", default=None, help="G-code file (default: next to this script)")
a = p.parse_args()

steps = int(round((a.k_end - a.k_start) / a.k_step))
ks = [round(a.k_start + i * a.k_step, 4) for i in range(steps + 1)]

SLOW, FAST = 20, 40                     # segment lengths, mm: slow - fast - slow
length = 2 * SLOW + FAST
x0 = (a.bed_size - length) / 2
y0 = (a.bed_size - (len(ks) - 1) * a.spacing) / 2
fil_area = math.pi * (a.filament / 2) ** 2


def e_per_mm(width, height):
    """Filament length per mm of path, with PrusaSlicer's rounded-rectangle line section."""
    return a.flow * ((width - height) * height + math.pi * (height / 2) ** 2) / fil_area


E = e_per_mm(a.width, a.layer)
g = []
pos = [0.0, 0.0]


def travel(x, y):
    g.append(f"G1 E-{a.retract:.2f} F{a.retract_speed * 60:.0f}")
    g.append(f"G0 X{x:.2f} Y{y:.2f} F9000")
    g.append(f"G1 E{a.retract:.2f} F{a.retract_speed * 60:.0f}")
    pos[:] = [x, y]


def line_to(x, y, speed, e_mm=E):
    d = math.hypot(x - pos[0], y - pos[1])
    g.append(f"G1 X{x:.2f} Y{y:.2f} E{d * e_mm:.5f} F{speed * 60:.0f}")
    pos[:] = [x, y]


g += [
    f"; Linear Advance test: K {ks[0]} to {ks[-1]} step {a.k_step}, front to back",
    f"; {a.hotend} C / bed {a.bed} C, layer {a.layer}, width {a.width}, {a.slow}-{a.fast}-{a.slow} mm/s",
    "G90", "M83", f"M204 S{a.accel} T{a.accel}", "M107",
    f"M104 S{a.hotend}", f"M140 S{a.bed}",
    "G28", "M420 S1 Z10 ; saved mesh",
    "G1 Z5 F600", "G1 X10 Y5 F6000",
    f"M190 S{a.bed}", f"M109 S{a.hotend}",
    "M900 K0",
    "; purge",
    "G1 Z0.3 F600",
]
pos[:] = [10, 5]
purge = e_per_mm(0.8, 0.3)
line_to(200, 5, 25, purge)
line_to(200, 5.8, 25, purge)
line_to(10, 5.8, 25, purge)
g.append(f"G1 Z{a.layer:.2f} F600")

for i, k in enumerate(ks):
    y = y0 + i * a.spacing
    g.append(f"; line {i + 1}: K {k}")
    g.append(f"M900 K{k}")
    travel(x0, y)
    line_to(x0 + SLOW, y, a.slow)
    line_to(x0 + SLOW + FAST, y, a.fast)
    line_to(x0 + length, y, a.slow)
    tick = 8 if i % 5 == 0 else 3
    travel(x0 - 2 - tick, y)
    line_to(x0 - 2, y, a.slow)

g.append("M900 K0")
y_last = y0 + (len(ks) - 1) * a.spacing
g.append("; guide marks at the speed changes")
for x in (x0 + SLOW, x0 + SLOW + FAST):
    for ya, yb in ((y0 - 9, y0 - 4), (y_last + 4, y_last + 9)):
        travel(x, ya)
        line_to(x, yb, a.slow)

g += [
    f"G1 E-{a.retract:.2f} F{a.retract_speed * 60:.0f}",
    "G91", "G1 Z10 F600", "G90",
    "M104 S0", "M140 S0", "M107",
    f"G0 X0 Y{a.bed_size - 10:.0f} F6000 ; present the bed",
    "M84",
]

out = a.output or os.path.join(HERE, f"linear_advance_K{ks[0]:g}-{ks[-1]:g}_{a.hotend}C.gcode")
with open(out, "w", newline="\n") as f:
    f.write("\n".join(g) + "\n")
print("Wrote", out)
print(f"{len(ks)} lines, front line K {ks[0]}, back line K {ks[-1]}; long ticks at K",
      ", ".join(str(ks[i]) for i in range(0, len(ks), 5)))
