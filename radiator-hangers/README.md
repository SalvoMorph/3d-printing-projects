# Radiator Hangers

J-shaped hangers for towels and bathrobes on a tubular towel radiator. Each one threads between two neighbouring tubes and locks by gravity: no screws, no glue. They fit between any two tubes, so you can place as many as you like.

![Preview](preview.png)

## How it works

- **Lock.** Same profile as the [fan heater hook](../fan-heater-hook/), whose fit test went well on the radiator: the hanger rests on one tube and a finger behind the tube above stops it from turning. It is designed for 23 mm tubes with a 12 mm gap (35 mm pitch).
- **Installation.** Hold the hanger with the J pointing at you, push the finger through the gap, then swing the J down. To remove it, swing it up by about 50° and pull it out. A light tug upwards won't release it.
- **J.** The opening is 15 mm wide and 22 mm deep, with a rounded tip that leans outwards. Edges are chamfered so they don't catch the fabric.

`--check` simulates the installation and calculates the stress. With 3 kg, a soaked bathrobe, it peaks at 7.1 MPa (4.7 MPa with 2 kg) counting only the perimeters. This is a calculation, not a load test.

**Heat.** PETG softens at around 70-80 °C and creeps slowly under load before that. Keep the radiator below about 60 °C and replace a hanger that starts to open up.

## Print settings

PETG with the `PETG BIANCO TAZZE @MEGA` preset (240 °C, bed 75 °C, Linear Advance `M900 K0.8`) and `print_overrides.ini`: 0.32 mm layers, 3 perimeters, 15% gyroid infill, 5 mm brim, no supports, topmost face ironed.

| Plate | Time | Filament |
|---|---|---|
| 1 hanger | 18 m | 7 g |
| 4 hangers | 1 h 11 m | 28 g |

The hangers print on their side, so the filament runs along the load. Print one first and try it, then the plate. Snap or cut the brim off afterwards.

For a heavier load, `--width 16` takes a few minutes more and lowers the stress by a quarter.

## Customising

```
python generate.py [--tube 23] [--pitch 35] [--wall-tube 50] [--width 12] [--opening 15] [--depth 22]
                   [--count 4] [--check] [--gcode] [--no-preview]
```

Requirements:

```
pip install manifold3d trimesh matplotlib numpy scipy
```
