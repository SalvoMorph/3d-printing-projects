# PrusaSlicer presets

The PrusaSlicer 2.9 user presets used for every project in this repository, for an Anycubic i3 Mega S with a 0.4 mm nozzle running the knutwurst Marlin firmware (see [firmware](../firmware/)).

Preset names are kept exactly as they appear in PrusaSlicer, some of them in Italian: *rosso* = red, *bianco* = white, *veloce* = fast, *qualità* = quality, *tazze* = cups.

## Printer

| Preset | Notes |
|---|---|
| `Anycubic i3 Mega S - PLA ROSSO` | Main profile. 4.4 mm retraction, firmware-matched machine limits, start G-code enables the saved bed mesh (`M420 S1 Z10`) |
| `Anycubic i3 Mega S - Copy` | Older copy with 6 mm retraction |

## Filament

| Preset | Nozzle / bed | Linear Advance |
|---|---|---|
| `PLA ROSSO @MEGA` | 210/200 °C, 65/60 °C | `M900 K0.6` |
| `PLA VELOCE @MEGA` | 215/210 °C, up to 13 mm³/s | `M900 K0.6` |
| `Generic PLA @MEGA - Copy` | 210/190 °C | `M900 K0.6` |
| `PETG BIANCO TAZZE @MEGA` | 240 °C, 75/70 °C, flow 0.95, 4 mm retraction | `M900 K0.8` |
| `Generic PETG @MEGA - Anycubic` | 230 °C, 65/60 °C | `M900 K0.8` |

Each filament preset sets its own Linear Advance K in its start G-code, so switching between PLA and PETG never keeps the wrong value. The K values come from the [Linear Advance test](../linear-advance-test/).

## Print

`0.20mm QUALITY @MEGA - Copy`, `BOX QUALITA 0.20mm`, `BOX VELOCE 0.28mm`, `BOWL VELOCE QUALITA 0.28mm`, `STAND 0.20mm` and `TAZZE PETG 0.24mm`: the print settings used by the projects, named after the part they were tuned for.

## Installing

The presets inherit from PrusaSlicer's built-in Anycubic profiles, so install the **Anycubic** vendor bundle in the Configuration Wizard first. Then copy the `printer`, `print` and `filament` folders into `%APPDATA%\PrusaSlicer` (Windows) and restart PrusaSlicer.

The physical printer (the OctoPrint connection) is not included: add your own in PrusaSlicer.

## Updating this folder

```powershell
python sync.py
```

It copies the current presets from `%APPDATA%\PrusaSlicer`, removes the ones deleted there, skips physical printers and blanks any print host address, API key or certificate path.
