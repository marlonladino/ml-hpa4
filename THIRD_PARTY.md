# Third-party material

The CERN-OHL-S licence of this project does not cover the items below.

| Item | Where | Source and terms |
|---|---|---|
| KiCad library symbols, footprints and 3D models | Inside `hw/*.kicad_sch`, `hw/hpa4.kicad_pcb`, and the board in the STEP files | KiCad libraries, CC-BY-SA 4.0 with KiCad's exception for use in designs (https://www.kicad.org/libraries/license/) |
| Symbols and footprints converted with easyeda2kicad | `hw/libs/lcsc/lcsc.kicad_sym`, `hw/libs/lcsc/lcsc.pretty/` | EasyEDA / LCSC. Pin tables and land patterns were checked against datasheets and some were corrected |
| Jack, toggle, USB-C and U3 shapes | Inside `out/fab/hpa4_revB.step` and the `hpa4_enclosure_assembly.step` files | EasyEDA / LCSC 3D models. The separate model files are not included |
| Open source hardware logo | Bottom silkscreen | The community gear logo (https://oshwa.org), drawn from the KiCad Symbol library |

Product and company names belong to their owners. Datasheets are not included; links are in `parts/bom_master.csv`.
