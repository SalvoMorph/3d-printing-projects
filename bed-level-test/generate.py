"""Bed levelling test: 5 single-layer squares, one near each corner and one in the centre.

  python generate.py           # STL only
  python generate.py --gcode   # also slice with PrusaSlicer (PLA)
"""
import argparse
import os
import struct
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS = os.path.join(os.environ.get("APPDATA", ""), "PrusaSlicer")

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("--bed", type=float, default=210, help="side of the square bed, mm")
p.add_argument("--size", type=float, default=30, help="side of each square, mm")
p.add_argument("--margin", type=float, default=15, help="distance from the bed edge, mm")
p.add_argument("--layer", type=float, default=0.2, help="thickness = first layer height, mm")
p.add_argument("--z-offset", type=float, default=0, help="Z offset in the G-code, mm (negative = nozzle closer)")
p.add_argument("--gcode", action="store_true", help="also generate the G-code with PrusaSlicer")
p.add_argument("--printer-preset", default=os.path.join(PRESETS, "printer", "Anycubic i3 Mega S - PLA ROSSO.ini"))
p.add_argument("--filament-preset", default=os.path.join(PRESETS, "filament", "PLA ROSSO @MEGA.ini"))
p.add_argument("--prusaslicer", default=r"C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe")
a = p.parse_args()

# Box corners are indexed by bits: x = 1, y = 2, z = 4. Faces are wound outwards.
FACES = [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4),
         (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)]

lo, hi, mid = a.margin, a.bed - a.margin - a.size, (a.bed - a.size) / 2
triangles = []
for x, y in [(lo, lo), (hi, lo), (mid, mid), (lo, hi), (hi, hi)]:
    v = [(x + a.size * (i & 1), y + a.size * (i >> 1 & 1), a.layer * (i >> 2)) for i in range(8)]
    triangles += [[v[i] for i in f] for f in FACES]

stl = os.path.join(HERE, "squares.stl")
with open(stl, "wb") as f:
    f.write(b"bed level test".ljust(80) + struct.pack("<I", len(triangles)))
    for t in triangles:
        f.write(struct.pack("<12fH", 0, 0, 0, *[c for vertex in t for c in vertex], 0))
print("Wrote", stl)

if a.gcode:
    suffix = f"_z{a.z_offset:+.2f}" if a.z_offset else ""
    out = os.path.join(HERE, f"bed_level_test_{a.layer:.2f}mm_PLA{suffix}.gcode")
    subprocess.run([a.prusaslicer, "--load", a.printer_preset, "--load", a.filament_preset,
                    "--load", os.path.join(HERE, "print_overrides.ini"),
                    f"--layer-height={a.layer}", f"--first-layer-height={a.layer}",
                    f"--z-offset={a.z_offset}",
                    "--export-gcode", "--output", out, stl], check=True)
    print("Wrote", out)
