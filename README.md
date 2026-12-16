# 3D Printing Projects

Parametric, functional 3D-printed organisers for the home. Every model is generated from a Python script, so you can change the measurements to fit your own cabinet, cups or remotes and regenerate the STL files.

All parts are designed for a small print bed (Anycubic i3 Mega S, 210 × 210 mm) and print **without supports**.

## Projects

| Project | What it is | Material | Print time |
|---|---|---|---|
| [Espresso cup tower](espresso-cup-tower/) | Stack of 3 Voronoi-patterned shelves for a 24 × 24 × 33 cm cabinet: holds 20 espresso cups and 14 saucers | PETG | ~41 h, ~578 g |
| [Tea cup shelf](tea-cup-shelf/) | Raised two-module Voronoi shelf for a 30 × 24 × 33 cm cabinet: 6 tea cups below, 6 above | PETG | ~22 h 40 m, ~344 g |
| [Remote holder](remote-holder/) | Desk block with 3 tilted slots for remotes, an AirPods case pocket, steel-shot ballast and a removable Xbox controller stand | PLA | ~16 h, ~235 g |
| [Mushroom toothpick jar](toothpick-jar/) | Screw-top jar for ~550 toothpicks with a fly agaric cap; a fixed hole in one of the dots lets them out one at a time | PLA | ~4 h 05 m, ~73 g |
| [Fan heater hook](fan-heater-hook/) | Hangs a small fan heater by its handle under a towel radiator, 60 mm from the wall; locks between two tubes without screws | PETG | ~58 m, ~24 g |
| [Radiator hangers](radiator-hangers/) | J-shaped hangers for towels and bathrobes that lock between two tubes of a towel radiator without screws | PETG | ~18 m, ~7 g each |

<p>
  <img src="espresso-cup-tower/preview_voronoi.png" width="24%" alt="Espresso cup tower">
  <img src="tea-cup-shelf/preview.png" width="24%" alt="Tea cup shelf">
  <img src="remote-holder/preview.png" width="24%" alt="Remote holder">
  <img src="toothpick-jar/preview.png" width="24%" alt="Mushroom toothpick jar">
</p>

## Repository layout

Each project folder contains:

- `generate.py`: the parametric model. Run it to rebuild the STL files and the preview image.
- `*.stl`: ready-to-print parts, already oriented for printing.
- `preview*.png`: renderings of the model.
- `print_overrides.ini` (where present): the PrusaSlicer settings used for command-line slicing.
- `README.md`: design notes, print settings, bill of materials and assembly steps.

G-code is not included: it is specific to one printer and filament. Slice the STL files with your own profile, or use `python generate.py --gcode` where the project supports it.

## Getting started

Requires Python 3 and a few libraries:

```powershell
pip install manifold3d trimesh matplotlib numpy
```

Then, from a project folder:

```powershell
python generate.py
```

Projects with command-line options show them with `python generate.py -h`. The others keep their measurements in a `PARAMETERS` section at the top of the script.

To generate G-code automatically, the scripts call `prusa-slicer-console` (PrusaSlicer 2.9). They default to the author's local PrusaSlicer presets, which are published in [prusaslicer](prusaslicer/); pass your own with `--printer-preset` and the filament options listed by `-h`.

## Printer setup

- [prusaslicer](prusaslicer/): the PrusaSlicer printer, print and filament presets.
- [firmware](firmware/): EEPROM backup of the stock firmware and the values calibrated after flashing knutwurst Marlin.
- [bed-level-test](bed-level-test/) and [linear-advance-test](linear-advance-test/): calibration prints.

## License

[CC BY 4.0](LICENSE): you may share and adapt these models, including commercially, as long as you give credit.
