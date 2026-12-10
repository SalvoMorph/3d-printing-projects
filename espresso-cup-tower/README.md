# Espresso cup & saucer tower

A tower of 3 stackable shelves for a cabinet with an inside of **24 × 24 × 33 cm** (W × D × H).
It holds **20 espresso cups** (capacity 23) and **14 saucers** in 2 stacks of 7.

![preview](preview_voronoi.png)

## How it's built

- **3 identical stacked shelves**, each 236 × 200 × 79 mm.
- Each shelf is made of **two halves** (left and right, 118 × 200 mm), because the Anycubic i3 Mega S bed is 21 × 21 cm. The halves are joined in the middle with **3 M4×25 bolts + nuts**.
- The shelves **align on top of each other** with printed pins (Ø 5 mm) that fit into the two rear columns.
- **Voronoi pattern** (rounded organic cells) on the top and the walls. The holes in the top are about 15–20 mm, smaller than the foot of a cup, so the cups stand securely. The wall holes close at 45° when printed, so no supports are needed.
- **Lightweight**: 4 mm top, 3 mm walls, a front apron under the edge of the top.
- **Printed upside down** (top on the bed): no supports, and the surface the cups stand on comes out smooth from the bed.

## Layout in the cabinet

| Level | Contents | Height available |
|---|---|---|
| Cabinet floor | 9 cups (3 rows of 3, the first row sticks out into the 4 cm at the front) | 67 mm at the front, 69 mm inside |
| Shelf 1 | 6 cups | 67 / 69 mm |
| Shelf 2 | 6 cups (5 in the rendering) | 67 / 69 mm |
| Shelf 3 (top) | 2 stacks of 7 saucers, **staggered diagonally** + 2 cups in the free corners | 93 mm |

Two 120 mm saucers don't fit side by side in 236 mm, so the stacks are staggered: one at the front left and one at the back right.

> **Measurements to confirm.** Cup and saucer sizes are estimates: cups at most 62 mm tall, saucers Ø 120 mm, a stack of 7 about 70 mm tall. If your cups are taller, use `--clearance` (the space at the front is the clearance minus the 8 mm apron). The script warns you if there is no room left at the top for the saucer stack.

## Available patterns

| Pattern | Command | Time per half (0.24 mm) | PETG per half |
|---|---|---|---|
| **Voronoi** (chosen) | `python generate.py` | 6h44 | 96 g |
| Gradient Voronoi | `python generate.py gradient` | about 7h40* | 104 g |
| Bubbles | `python generate.py bubbles` | about 7h30* | 109 g |

Times with the optimized settings (v2), 0.24 mm layer. *Estimate: gradient and bubbles were measured with the v1 settings (8h55 and 8h42), and v2 saves about 14%.

Each command overwrites `shelf_left.stl`, `shelf_right.stl` and `pins.stl` (and the G-code, if you use `--gcode`) and creates `preview_<pattern>.png`. After trying another pattern, run `python generate.py` again to go back to Voronoi.

## Files

| File | Contents |
|---|---|
| `generate.py` | Parametric model: generates the STLs, the rendering and (with `--gcode`) the G-code |
| `shelf_left.stl`, `shelf_right.stl` | Left and right half of a shelf, already oriented for printing |
| `pins.stl` | 8 alignment pins (Ø 5 × 19 mm) |
| `print_overrides.ini` | Print settings used for command-line slicing |
| `preview_voronoi.png`, `preview_gradient.png`, `preview_bubbles.png` | Renderings of the three patterns |

The G-code is not included: `python generate.py --gcode` generates `shelf_left_0.24mm_PETG.gcode`, `shelf_right_0.24mm_PETG.gcode` and `pins_0.24mm_PETG.gcode` (PETG, 0.24 mm layer, for the Mega S).

## Using `generate.py`

Install the libraries (once):

```powershell
pip install manifold3d trimesh matplotlib numpy
```

Run the script from the project folder. With no options it uses the Voronoi pattern and the default sizes, and generates the STLs and the rendering:

```powershell
python generate.py
```

With `--gcode` it also creates the G-code (left half, right half, pins) and prints the total for the whole tower at the end:

```powershell
python generate.py --gcode
```

More examples:

```powershell
python generate.py --clearance 80 --gcode
```

```powershell
python generate.py bubbles --gcode
```

```powershell
python generate.py --cabinet 250 240 330 --seed 12 --gcode --layer 0.28
```

All options (sizes in mm):

| Option | Default | Meaning |
|---|---|---|
| `voronoi` / `gradient` / `bubbles` | `voronoi` | Hole pattern |
| `--cabinet W D H` | 240 240 330 | Cabinet inside dimensions: the width of the halves is calculated automatically |
| `--gap` | 2 | Clearance per side between the shelves and the cabinet |
| `--depth` | 200 | Shelf depth (max 205, to fit on the bed) |
| `--clearance` | 75 | Height under each top: **increase it for taller cups** |
| `--shelves` | 3 | Number of stacked shelves |
| `--top-thickness` | 4 | Thickness of the top |
| `--wall-thickness` | 3 | Thickness of the side and back walls |
| `--cell` | 19 | Average size of the Voronoi cells in the top (about 90% of that on the walls) |
| `--seed` | 7 | Design number: change it for a different design |
| `--gcode` | off | Also generate the G-code |
| `--layer` | 0.24 | Layer height for the G-code |
| `--no-preview` | off | Skip the PNG rendering (faster) |
| `--printer-preset`, `--filament-preset` | Mega S / PETG BIANCO TAZZE | PrusaSlicer presets to use |
| `--prusaslicer` | `C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe` | Path to the PrusaSlicer console executable |

The script stops with an error if a half doesn't fit on the bed or if the tower doesn't fit in the cabinet. It warns you if there's no room left at the top for the saucers.

`python generate.py -h` shows the full help. The more technical sizes are in the `PARAMETERS` section at the top of the file:

| Parameter | Value | Meaning |
|---|---|---|
| `APRON` | 8 | Height of the front apron (the space at the front is `H_LEG - APRON`) |
| `RIB`, `RIB_WALL` | 2.6 / 2.4 | Thickness of the ribs between the cells |
| `GRAD_PLATE`, `GRAD_WALL` | (10, 21), (10, 22) | Gradient: smallest cells (at the edges) and largest (in the middle) |
| `BUBBLE_D`, `BUBBLE_D_WALL` | (7, 22), (6, 18) | Bubbles: minimum and maximum diameter |

`CUP_SIZES`, `CUP_HANDLE` and `SAUCER_*` are used to draw the cups and saucers in the rendering and for the warning about the space at the top. The space under each top depends on `--clearance`.

## Printing

To print: **3 × `shelf_left`**, **3 × `shelf_right`**, **1 × `pins`**. Each half fits on the bed on its own.

| Part | Quantity | Time | PETG |
|---|---|---|---|
| Left half | 3 | 6h44 each | 96 g |
| Right half | 3 | 6h43 each | 96 g |
| Pins (8 in one print) | 1 | 27 min | 4 g |
| **Total** | | **about 41 hours** | **about 578 g** |

- **Filament**: white PETG.
- **PrusaSlicer presets**: printer `Anycubic i3 Mega S - PLA ROSSO` (connected to OctoPrint), filament `PETG BIANCO TAZZE @MEGA`, print `TAZZE PETG 0.24mm @MEGA`. These are the author's local presets and won't exist on your machine: pass your own printer and filament preset names with `--printer-preset` and `--filament-preset`.
- **Main settings**: 0.24 mm layer, 2 perimeters, 25% cubic infill, nozzle 240 °C, bed 75 °C on the first layer and 70 °C after that, no supports, no ironing.
- **Speed optimizations (v2)**, about −1h10 per half: accelerations up to the Mega S limit, retraction only when crossing perimeters, inner perimeters at 60 mm/s, travel at 180 mm/s. External perimeters stay at 45 mm/s.
- **Tip**: print **one left half** first and check that your cups fit under the top. If they do, print the rest.
- **Removal**: PETG sticks very well to the Ultrabase. Wait until the bed is **cold**.

The easiest way to regenerate the G-code is `python generate.py --gcode`. Alternatively, by hand (PowerShell, from the project folder):

```powershell
& "C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe" --load "$env:APPDATA\PrusaSlicer\printer\Anycubic i3 Mega S - PLA ROSSO.ini" --load "$env:APPDATA\PrusaSlicer\filament\PETG BIANCO TAZZE @MEGA.ini" --load print_overrides.ini --export-gcode --output shelf_left_0.24mm_PETG.gcode shelf_left.stl
```

> Note: the PrusaSlicer 2.9.6 command-line version crashes if you pass it a **full** print preset. That's why `print_overrides.ini` is used: it contains only the changed settings. Inside PrusaSlicer, just select the preset.

Sending to OctoPrint is done from PrusaSlicer with the "Send to printer" button (physical printer `Anycubic i3 Mega S - OctoPrint`).

## What you need to assemble it

- 3 left halves + 3 right halves, printed
- 8 printed pins (`pins.stl`), or Ø 5 mm wooden dowels cut to 19 mm
- **9 M4×25 bolts** + **9 M4 nuts** (3 per shelf)
- An Allen key or screwdriver, and pliers or a 7 mm wrench for the nuts

## Assembly

1. Remove any thin strings left in the holes. Check that the pins (5.4 mm holes) and the bolts fit: if needed, clean out the holes with a 5.5 or 4.5 mm drill bit.
2. **For each shelf**: insert 3 M4 nuts into the hex pockets of the **right half**, on the inner side of the blocks in the middle.
3. Put the two halves together and drive the 3 bolts in from the **left half**: one through the front apron and two through the rear column (top and bottom).
4. Place the **first shelf** on the cabinet floor, with its back against the back wall. The 9 floor cups go underneath, with the first row sticking out slightly at the front.
5. Insert **4 pins** into the column holes on the top of the first shelf (2 per half).
6. Place the **second shelf** on top, guiding the pins into the holes at the base of its columns.
7. Repeat with 4 more pins and the **third shelf**.
8. Arrange the cups (6 per shelf) and, at the top, the 2 saucer stacks staggered diagonally with 2 cups in the free corners.

To take the tower out of the cabinet, remove one shelf at a time: the pins are not glued.
