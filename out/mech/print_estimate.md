# Enclosure print and hardware estimate (scripts/make_release.py)

Filament from the exported STL volumes × 1.27 g/cm³ (PETG) × 0.85 solid fraction (**assumption**, the mech/README print settings on 2.5 mm walls). The real figure comes from your slicer.

| Part | Qty / unit | Solid volume (cm³ each) | Filament (g, all) |
|---|---|---|---|
| tray | 1 | 40.7 | 44 |
| lid | 1 | 59.6 | 64 |
| front_plate | 1 | 26.5 | 29 |
| rear_plate | 1 | 27.0 | 29 |
| knob | 4 | 2.4 | 10 |
| jack_spacer | 4 | 0.1 | 0 |
| **total per unit** | | | **177 g ≈ 4.42 USD** at 25 USD/kg (**assumption**) |

| Hardware per unit (mech/README BOM) | Qty | USD each (**assumption**) |
|---|---|---|
| M3 x 5.7 heat-set insert | 10 | 0.08 |
| M3 x 6 pan head + washer | 4 | 0.06 |
| M3 x 8 button head | 6 | 0.06 |
| rubber bumper 10-12 x 3 | 4 | 0.10 |
| Ø3 PMMA rod (5.8 mm) | 1 | 0.10 |
| **total** | | **1.90** |

Not included: the optional M7 pot nuts (see `docs/reviews/n15_pot_nut.md`), printer time, failed prints.
