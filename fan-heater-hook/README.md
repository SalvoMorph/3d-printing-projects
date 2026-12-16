# Fan Heater Hook

A one-piece hook that hangs a small fan heater by its carry handle under a tubular towel radiator, with **60 mm free behind it** for the rear air intake. It threads between the two lowest tubes and locks by gravity: no screws, no glue.

![Preview](preview.png)

## Safety

- **Check the heater's manual first.** Many fan heaters are only approved for standing on the floor, and hanging one can defeat its tip-over switch. Follow the bathroom distances from bath, shower and sockets.
- **Add a metal backup.** Loop a thin steel cable or chain through the handle and around a radiator tube, so the heater can't fall if the plastic gives way.
- **PETG softens at around 70-80 °C** and creeps slowly under load before that. Keep the radiator below about 60 °C, don't leave the heater running unattended, and check the hook regularly. Replace it if the arm bends, whitens or cracks.

## How it works

**Two tubes, not one.** The handle hangs about 63 mm in front of the tubes. A hook on a single tube would swing round until the heater sat under it, and the wall distance would be lost. Here the hook rests on the lowest tube while a finger behind the second one stops it from turning.

**Installation.** Hold the hook with the arm pointing at you, push the finger through the gap between the two lowest tubes, then swing the arm down. Slide the slot of the heater's handle over the tongue. The 3.5 mm lip keeps the handle from sliding off the front.

**Tongue.** Its top is rounded across the width to follow the elliptical slot (49 × 14.5 mm), and it is as long as the handle is deep, so the heater doesn't tip.

**Fit.** Designed for 23 mm tubes with a 12 mm gap between them (35 mm pitch), measured on the radiator. `--check` simulates the fit:

| Tube | Goes in from the front | Wall distance |
|---|---|---|
| 22 mm | yes | about 58 mm |
| 23 mm | yes | about 60 mm |
| 24 mm | yes | about 62 mm |
| 25 mm | no: regenerate with `--tube 25` | - |

With a 1.5 kg heater the calculated bending stress peaks at 3.8 MPa, counting only the perimeters. This is a calculation, not a load test.

## Print settings

PETG with the `PETG BIANCO TAZZE @MEGA` preset (240 °C, bed 75/70 °C, Linear Advance `M900 K0.8`) and `print_overrides.ini`:

| Part | Layer | Supports | Time | Filament |
|---|---|---|---|---|
| `fit_test.stl` (print first) | 0.32 mm | none | 13 m | 4 g |
| `hook.stl` | 0.32 mm | none | 58 m | 24 g |

The hook prints on its side, so the filament runs along the load instead of across the layers. It has 3 wide perimeters (1.6 mm in all) and 15% gyroid infill, and only the topmost face is ironed. An 8 mm brim holds it down: without it, the first print came off the bed half way. Snap or cut the brim off afterwards.

## Steps

1. Print `fit_test.stl` and try it on the radiator. It should go in from the front and swing down freely.
2. If it doesn't fit, or wobbles a lot, measure the tubes and regenerate with `--tube` and `--pitch`.
3. Print `hook.stl`, hang the heater switched off and leave it for a day before using it.

## Customising

```
python generate.py [--tube 23] [--pitch 35] [--wall-tube 50] [--wall-gap 60] [--drum 45]
                   [--handle-depth 40] [--drop 20] [--check] [--gcode] [--no-preview]
```

| Option | Default | Meaning |
|---|---|---|
| `--tube` | 23 | Radiator tube diameter |
| `--pitch` | 35 | Distance between the axes of the two lowest tubes |
| `--wall-tube` | 50 | From the wall to the back of the tubes |
| `--wall-gap` | 60 | Free space between the wall and the rearmost point of the heater |
| `--drum` | 45 | How far the rear drum sticks out behind the handle |
| `--handle-depth` | 40 | Handle depth, front to back |
| `--drop` | 20 | Gap between the lowest tube and the top of the heater |

Requirements:

```
pip install manifold3d trimesh matplotlib numpy scipy
```
