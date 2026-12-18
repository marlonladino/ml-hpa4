# ML-HPA4

An open source hardware USB DAC with **four independent stereo headphone outputs**, designed by Marlon Ladino.

<p align="center"><img src="docs/images/pcb_3d.gif" width="560" alt="Rotating 3D view of the ML-HPA4 circuit board, front and back"></p>

**[Explore the interactive architecture diagram →](https://marlonladino.github.io/ml-hpa4/architecture_diagram.html)**

> **Not built yet.** The design passes its automated checks, but no prototype has been made or measured. Treat it as an
> untested rev B: read [docs/STATUS.md](docs/STATUS.md) and follow the [bring-up plan](docs/bringup_test_plan.md),
> which includes the headphone safety steps, before you connect headphones.

## What it does
ML-HPA4 connects to a computer with one USB-C cable and drives up to four pairs of headphones. The computer sees **four
separate USB sound cards**, so each listener can hear something different, or everyone can share the same audio.

- **Four headphone outputs:** each has its own 6.35 mm stereo jack and volume knob.
- **Source switches:** output 1 always plays source 1. Outputs 2, 3 and 4 each have a three-position switch:

  | Switch | Output 2, 3 or 4 plays |
  |---|---|
  | `1` | Source 1, the same audio as output 1 |
  | `OFF` | Nothing (muted) |
  | `2`, `3` or `4` | Its own source |

- **No drivers or firmware:** it uses standard USB audio, meant for Windows, macOS and Linux.
- **Two USB-C inputs on the back:** "USB" goes to the computer. "5V DC" powers the audio circuits and is **required for
  sound**; use a supply of 2 A or more.
- **Status light:** green means ready to play, amber means the 5 V supply is missing, and off means no computer or it is asleep.
- **Quiet switching by design:** the outputs stay muted for about 0.3 s after power-up and mute again when either cable is
  unplugged.

![Closed enclosure, front view](out/mech/render_iso.png)

| | Design target (not measured) |
|---|---|
| Audio format | USB Audio Class 1, 16-bit, 32 / 44.1 / 48 kHz |
| Maximum output | 1.0 Vrms |
| Headphones | 16–300 Ω |
| Output impedance | < 1 Ω |
| THD+N | < 0.01 % at 1 mW into 32 Ω |
| SNR | > 100 dB(A) |
| Size | 160 × 100 × 65 mm |

## Design architecture
Each source has its own USB bridge and DAC, and each output has its own headphone driver:

```mermaid
flowchart LR
  PC["Computer<br/>USB-C"] --> HUB["USB hub<br/>CH334F"]
  HUB --> BR["4 × USB audio bridge<br/>PCM2706C"]
  BR -- "I²S" --> ISO["Isolation buffers<br/>74LVC125A"]
  ISO --> DAC["4 × DAC<br/>PCM5102A"]
  DAC --> BUF["4 × buffer<br/>OPA1612"]
  BUF --> SW["Source switches<br/>outputs 2–4"]
  SW --> VOL["4 × volume"]
  VOL --> AMP["4 × headphone driver<br/>OPA1622"]
  AMP --> JACK["4 × 6.35 mm jack"]
  DC["5V DC<br/>USB-C"] --> PWR["Low-noise supplies<br/>3.3 V, +4.2 V, −3.9 V"]
  PWR --> DAC & BUF & AMP
```

- **Two power domains:** USB powers only the hub and the bridges. The DACs and amplifiers run from the 5 V input, so the
  headphones do not load the computer's port. Buffers on the boundary stop one side from feeding the other when it is off.
- **No output capacitors:** the amplifiers run from positive and negative supplies, so they connect straight to the jacks.
- **Level set before the amplifiers:** the signal is reduced to 1.0 Vrms right after the DAC, and the drivers run at a fixed
  gain of 1.
- **One 4-layer board:** 150 × 94 mm, with an unbroken ground layer. USB and digital parts sit at the back, the audio
  outputs at the front.

More detail: [interactive diagram](https://marlonladino.github.io/ml-hpa4/architecture_diagram.html) (every chip, its purpose
and its connections), [architecture document](docs/architecture.md), [design decisions](docs/decisions),
[schematic PDF](out/schematic/hpa4_schematic.pdf).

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
