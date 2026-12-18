# ML-HPA4

An open source hardware USB DAC with **four independent stereo headphone outputs**, designed by Marlon Ladino.

![Enclosure](out/mech/render_iso.png)

> **Not built yet.** The design passes its automated checks, but no prototype has been made or measured. Treat it as an
> untested rev B: read [docs/STATUS.md](docs/STATUS.md) and follow the [bring-up plan](docs/bringup_test_plan.md),
> which includes the headphone safety steps, before you connect headphones.

## What it does
- One USB-C cable to the computer. An internal hub presents **four USB audio devices**; no driver and no custom firmware.
- Output 1 plays source 1. Outputs 2–4 each have a switch: **source 1 / off / own source**.
- Each output has its own volume knob and a 6.35 mm jack.
- The audio side needs a second USB-C supply (5 V, 2 A or more) on the rear "5V DC" input.

| | Design target (not measured) |
|---|---|
| Audio format | USB Audio Class 1, 16-bit, 32 / 44.1 / 48 kHz |
| Maximum output | 1.0 Vrms |
| Headphones | 16–300 Ω |
| Output impedance | < 1 Ω |
| THD+N | < 0.01 % at 1 mW into 32 Ω |
| SNR | > 100 dB(A) |
| Size | 160 × 100 × 65 mm |

Signal path, per channel: PCM2706C USB bridge → I²S → PCM5102A DAC → source switch → volume → OPA1622 headphone driver.
The reasons behind each choice are in [docs/decisions](docs/decisions).

## Build one
Start with [out/README.md](out/README.md). It covers ordering the PCB and assembly, 3D-print settings, assembly, and cost
(estimated at 133 USD each for 5 units).

| Folder | Contents |
|---|---|
| `hw/` | KiCad 10 schematic, PCB and libraries |
| `mech/` | Enclosure source (Python, build123d), fit check, exports |
| `out/` | Ready-to-use files: Gerbers, BOM, placement, schematic PDF, STL/3MF/STEP |
| `docs/` | Requirements, architecture, decisions, reviews, test plan |
| `scripts/` | Generators and checks |
| `parts/` | Master BOM and datasheet notes |

## Rebuild
The scripts expect macOS with KiCad 10 in `~/Applications/KiCad` and Python 3.12.

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
bash scripts/export_fab.sh
.venv/bin/python mech/enclosure.py
.venv/bin/python mech/fit_check.py
.venv/bin/python scripts/make_release.py
```

3D models from EasyEDA/LCSC are not included, because they are not ours to license. Before `export_fab.sh`, fetch them with
`easyeda2kicad --full --lcsc_id=<C number> --output hw/libs/lcsc/lcsc` for the jack, toggle, USB-C connector and U3
(the numbers are in `parts/bom_master.csv`). The schematic, PCB and Gerbers do not need them.

## Licence
Copyright 2026 Marlon Ladino.

This source describes Open Hardware and is licensed under the **CERN-OHL-S v2**. You may redistribute and modify this source
and make products using it under the terms of the CERN-OHL-S v2 ([LICENSE](LICENSE) or https://ohwr.org/cern_ohl_s_v2.txt).

This source is distributed WITHOUT ANY EXPRESS OR IMPLIED WARRANTY, INCLUDING OF MERCHANTABILITY, SATISFACTORY QUALITY AND
FITNESS FOR A PARTICULAR PURPOSE. Please see the CERN-OHL-S v2 for applicable conditions.

Source location: https://github.com/marlonladino/ml-hpa4

The licence covers this project's own work, scripts included. Third-party parts keep their own terms: see
[THIRD_PARTY.md](THIRD_PARTY.md).
