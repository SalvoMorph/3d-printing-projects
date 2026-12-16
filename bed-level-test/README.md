# Bed level test

Five 30 × 30 mm squares, one 0.2 mm layer thick: one near each corner and one in the centre of a 210 × 210 mm bed.

| Result | Nozzle | Fix |
|---|---|---|
| Separate, rounded lines that peel off | Too high | Raise the bed at that corner |
| Smooth, fused lines | Correct | None |
| Thin, rough layer with ridges | Too low | Lower the bed at that corner |

Turn the screws about 1/8 of a turn at a time, then print again.

`python generate.py --gcode` rebuilds the STL and slices it; `-h` lists the options.
