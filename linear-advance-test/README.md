# Linear Advance test

Calibration pattern for Marlin's Linear Advance (`M900 K`). It prints one line per K value on a single 0.2 mm layer. Each line runs slow (20 mm/s) for 20 mm, fast (70 mm/s) for 40 mm, then slow again. Short marks above and below the pattern show where the speed changes.

## Reading the result

The **front** line is the first K value (0.0 by default). Each line further back adds 0.1. A **long tick** on the left marks every fifth line: K 0.0, 0.5, 1.0 and 1.5.

| What the fast section looks like | K is |
|---|---|
| Thin at the start, blob or thick at the end | Too low |
| Even width from one speed change to the other | Correct |
| Thick at the start, gap or thin at the end | Too high |

Pick the most even line, work out its K by counting from the front, then send it from the OctoPrint terminal:

```
M900 K0.4
M500
```

A Bowden printer such as the i3 Mega S usually lands between 0.2 and 1.0. If the best line is at either end of the pattern, move the range with `--k-start` and `--k-end`, then print again.

K depends on the filament. PLA and PETG usually need different values, so test each one.

## Generating the G-code

```powershell
python generate.py
```

The defaults are for PLA on the i3 Mega S: 210 °C nozzle, 65 °C bed, 4.4 mm retraction, saved bed mesh enabled with `M420 S1`. For PETG, for example:

```powershell
python generate.py --hotend 240 --bed 75 --retract 4 --flow 0.95 --k-end 2.0
```

`python generate.py -h` lists every option. The G-code is written next to the script and is not tracked in git.
