# Tea cup shelf

A raised shelf for a cabinet with a **30 × 24 × 33 cm** interior (W × D × H): 6 cups underneath and 6 on top.
Reference cups: Ø 9.5 cm (13 cm with handle) and Ø 8 cm (12 cm with handle), 10 cm tall.

![preview](preview.png)

## Design

- **Two mirrored modules** (left and right), 146 × 200 × 132 mm each. The Anycubic i3 Mega S bed is 21 × 21 cm, so the full shelf (292 × 200 mm) does not fit in one piece.
- **Joined in the middle with 4 M4×25 bolts + nuts**: once bolted, the left side, back and right side form a rigid "U", with no legs in the middle.
- **6 mm top with a Voronoi pattern** (rounded organic cells), a solid border and a **front apron** under the edge to stiffen it. The sides and back also have the Voronoi pattern: the holes close at 45° in print orientation, so no supports are needed.
- **Space underneath**: 284 mm wide, 112 mm high at the front and 118 mm further back. It fits 2 rows of 3 cups, with **at most 2 large cups per row** (95 + 95 + 80 = 270 mm).
- **Space on top**: about 198 mm, for 6 cups of any type.
- **Printed upside down** (top on the bed): no supports, and the face the cups rest on comes out smooth from the bed. That is why ironing is not needed.

## Patterns

| Pattern | Command | Time per module | PETG per module |
|---|---|---|---|
| **Voronoi** (chosen) | `python generate.py` | 11h19 | 172 g |
| Honeycomb (20 mm hexagons) | `python generate.py honeycomb` | 11h37 | 182 g |

Times use the optimized settings (v2) with a 0.24 mm layer: about **22h40 and 344 g** in total for the 2 Voronoi modules.
The two patterns differ by about 18 minutes and 10 g per module, so the choice is mostly aesthetic. The honeycomb version is available as the `*_honeycomb` files.

## Files

| File | Contents |
|---|---|
| `generate.py` | Parametric model: generates the STLs, renderings and (with `--gcode`) the G-code |
| `module_left.stl`, `module_right.stl` | Voronoi modules, already oriented for printing |
| `module_left_honeycomb.stl`, `module_right_honeycomb.stl` | Honeycomb alternative |
| `print_overrides.ini` | Print settings used for command-line slicing |
| `preview.png`, `preview_honeycomb.png` | Renderings (Voronoi / honeycomb): in the cabinet, rear view, print orientation |

G-code is not included in the repository. Run `python generate.py --gcode` to generate `module_left_0.24mm_PETG.gcode` and `module_right_0.24mm_PETG.gcode` (or the `*_honeycomb_*` versions) for your own printer.

## Using `generate.py`

Install the libraries (once):

```powershell
pip install manifold3d trimesh matplotlib numpy
```

Run the script from the project folder. With no options it uses the Voronoi pattern and the default dimensions, and generates the STLs and the rendering:

```powershell
python generate.py
```

With `--gcode` it also creates the G-code, using PrusaSlicer with the PETG presets and `print_overrides.ini`. At the end it prints the times and grams:

```powershell
python generate.py --gcode
```

More examples:

```powershell
python generate.py honeycomb --gcode
```

```powershell
python generate.py --cabinet 320 240 330 --clearance 130 --gcode
```

```powershell
python generate.py --seed 3 --cell 22 --gcode --layer 0.28
```

All options (dimensions in mm):

| Option | Default | Meaning |
|---|---|---|
| `voronoi` / `honeycomb` | `voronoi` | Hole pattern |
| `--cabinet W D H` | 300 240 330 | Cabinet interior: the module width is computed automatically |
| `--gap` | 4 | Gap per side between shelf and cabinet |
| `--depth` | 200 | Shelf depth (max 205, to fit on the bed) |
| `--clearance` | 126 | Free height under the top |
| `--top-thickness` | 6 | Top thickness |
| `--wall-thickness` | 4 | Side and back wall thickness |
| `--cell` | 25 | Voronoi: average cell size on the top (88% of that on the walls) |
| `--seed` | 7 | Design number: change it for a different Voronoi |
| `--gcode` | off | Also generate the G-code |
| `--layer` | 0.24 | G-code layer height |
| `--no-preview` | off | Skip the PNG rendering (faster) |
| `--printer-preset`, `--filament-preset` | Mega S / PETG BIANCO TAZZE | PrusaSlicer presets to use |
| `--prusaslicer` | default install path | Path to `prusa-slicer-console.exe` |

The script stops with an error message if a module does not fit on the bed (max 205 × 205 × 205 mm) or if the shelf does not fit in the cabinet.

`python generate.py -h` shows the full help. The more technical dimensions are in the `PARAMETERS` section at the top of the file:

| Parameter | Value | Meaning |
|---|---|---|
| `APRON` | 14 | Height of the front apron under the top |
| `RIB`, `RIB_WALL` | 3, 3 | Rib width between cells |
| `HEX_AF` | 20 | Honeycomb: hexagon size |
| `WALL_HEX` | True | `False` = solid walls (but printing gets slower) |

`CUPS` and `CUP_H` are only used to draw the cups in the rendering. The space under the top depends on `--clearance`.

## Printing

- **Filament**: white PETG. It holds up to about 75–80 °C (cups still hot from the dishwasher) and does not deform under load like PLA.
- **PrusaSlicer presets**: printer `Anycubic i3 Mega S - PLA ROSSO` (connected to OctoPrint), filament `PETG BIANCO TAZZE @MEGA`, print `TAZZE PETG 0.24mm @MEGA`. These are the author's local presets (their names are in Italian and are used as-is by the script); pass your own with `--printer-preset` and `--filament-preset`.
- **Main settings**: 0.24 mm layer, 2 perimeters, 25% cubic infill, 240 °C nozzle (240 on the first layer), 75 °C bed on the first layer then 70 °C, no supports, no brim, no ironing.
- **Speed optimizations (v2)**, about 2 hours less per module without affecting visible quality:
  - accelerations up to the Mega S limit (1250 mm/s²; external perimeters at 800);
  - retract only when crossing a perimeter and only for travels over 3 mm (from about 17,900 to 7,600 retractions);
  - inner perimeters at 60 mm/s, travel at 180 mm/s, first layer at 25 mm/s;
  - "partial" vertical shell thickness, for less unnecessary solid infill.

  External perimeters stay at 45 mm/s. The resting face is formed on the bed, so it does not change.
- **Orientation**: already correct in the STLs (top on the bed).
- **Removal**: PETG sticks very strongly to the Ultrabase. Wait until the bed is **cold** before removing the part.

The easiest way to regenerate the G-code is `python generate.py --gcode`. Alternatively, by hand (PowerShell, from the project folder):

```powershell
& "C:\Program Files\Prusa3D\PrusaSlicer\prusa-slicer-console.exe" --load "$env:APPDATA\PrusaSlicer\printer\Anycubic i3 Mega S - PLA ROSSO.ini" --load "$env:APPDATA\PrusaSlicer\filament\PETG BIANCO TAZZE @MEGA.ini" --load print_overrides.ini --export-gcode --output module_left_0.24mm_PETG.gcode module_left.stl
```

> Note: the PrusaSlicer 2.9.6 command-line version crashes when given a **complete** print preset (for example one with `bed_temperature_extruder = 0`). That is why `print_overrides.ini` is used: it only contains the changed settings. Inside PrusaSlicer, just pick the `TAZZE PETG 0.24mm @MEGA` print preset.

Sending to OctoPrint is done from PrusaSlicer with the "Send to printer" button (physical printer `Anycubic i3 Mega S - OctoPrint`).

## What you need to assemble it

- 1 printed left module + 1 printed right module
- **4 M4×25 bolts** (socket or countersunk head) + **4 M4 nuts**
- An Allen key or screwdriver, and pliers or a 7 mm wrench for the nuts

## Assembly

1. Remove any thin strings left in the holes and check that the bolt holes are clear: if needed, run a 4.5 mm drill bit through them.
2. Insert the 4 M4 nuts into the hexagonal pockets of the **right module**, on the inner side of the lugs in the middle. If they are tight, warm the nut slightly or pull it in with the bolt.
3. Bring the two modules together and insert the 4 bolts from the **left module**: one in the front apron, one in the middle of the top, two in the back wall (top and bottom).
4. Tighten firmly, but not too much: PETG can be crushed.
5. Slide the shelf into the cabinet with the **back against the rear wall**. About 4 cm remains free at the front for the handles of the front row of cups.
