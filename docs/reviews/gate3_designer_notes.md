# Gate 3: schematic designer notes

_2026-12-14, schematic-designer. Input for the design-reviewer, who writes `gate3.md`._

## How to reproduce
```
sh scripts/build_schematic.sh
```
This script runs five steps in order:
1. `lcsc_pin_types.py`
2. `gen_schematic.py`
3. `kicad-cli sch erc --exit-code-violations --severity-all`
4. `compare_netlist.py`
5. PDF and SVG export

It exits non-zero if any step fails.

- `scripts/gen_schematic.py` + `scripts/layout.py` write the project. Every connection comes from `design/netlist_spec.yaml`, and `layout.py` holds only the part positions. Every field comes from `parts/bom_master.csv`. UUIDs are deterministic, so two runs give byte-identical files.
- Outputs:
  - `out/schematic/hpa4_schematic.pdf`: 10 pages.
  - `out/schematic/svg/*.svg`
  - `out/schematic/erc.rpt`
  - `out/schematic/hpa4.net`

## Results
| Check | Result |
|---|---|
| ERC (`--severity-all`) | **0 errors, 0 warnings**. No exclusions. KiCad's default-ignored checks stay ignored and are not relied on. "Global label only once" would also be clean: each net named by a single label uses a local label. |
| `compare_netlist.py` | **PASS, zero unexplained differences.** All 90 spec nets match exactly by REF.PAD set and by name. All 34 no_connect pins are unconnected. All 135 BOM parts are placed, and Value, Footprint, LCSC Part #, MPN and Datasheet equal the BOM. |
| `check_bom.py` | PASS. One warning, already known: pot stock 133. |

No ERC warnings remain, so none need a justification.

## Explained differences (allowed additions, nothing else changed)
1. **Test points TP1–TP18.**
   - Symbol `Connector:TestPoint`, footprint `TestPoint:TestPoint_Pad_D1.5mm`.
   - Excluded from the BOM, no LCSC number.
   - One test point on each of these nets: VBUS_J1, VBUS_F, V_USB, EFUSE_FAULT, V_AUX, V_SYS, V_POS, V_NEG, 3V3_D, 3V3_A, RAIL_EN, I2S_BCK, I2S_LRCK, I2S_DATA, I2S_SCK, AMP_EN.
   - GND gets two: TP7 on usb_power and TP18 on the dac sheet, as the audio measurement reference.
2. **Mounting holes H1–H4.**
   - `Mechanical:MountingHole`, footprint `MountingHole:MountingHole_3.2mm_M3`.
   - **Non-plated, no net**, because the enclosure is plastic and there is no chassis bond. Out of BOM.
3. **PWR_FLAGs** on GND, VBUS_F and V_AUX. These are the only nets whose power-input pins have no regulator or switch output driving them.
4. **Jack pad SN (J3–J6).** The spec already lists it as no_connect. The pad exists in the footprint but `AudioJack3_SwitchTR` has no SN pin, so it is simply absent from the netlist. That matches "left unconnected".

## Design-entry decisions (no design-intent change)
- **Pin electrical types in `hw/libs/lcsc/lcsc.kicad_sym`.** easyeda2kicad writes almost every pin as `unspecified`, which makes the ERC pin matrix meaningless. `scripts/lcsc_pin_types.py` sets the types from the datasheet pin tables; pin numbers, names and positions are unchanged. Three choices need a note:
  - TPS2121: OUT pin 8 is passive. Pin 1 is the power output, and two power outputs on one net are an ERC error.
  - TPS2121: ST is passive. The spec ties it to GND.
  - PCM2706C: FUNC3 is an input. It is an input in FSEL = 0 mode and is tied low.
- **Hidden pin names** (numbers still shown) on 4 small lcsc symbols: pot, ferrite, USBLC6 and crystal. Their names only repeated the numbers or overlapped inside the body.
- **3D model paths** in `hw/libs/lcsc/lcsc.pretty/*.kicad_mod` now use `${KIPRJMOD}/libs/lcsc/lcsc.3dshapes/…`.
- **Library tables.** This Mac has no global KiCad library tables, because the GUI has never been run. `hw/sym-lib-table` and `hw/fp-lib-table` therefore list the stock libraries used, via `${KICAD10_SYMBOL_DIR}` / `${KICAD10_FOOTPRINT_DIR}`, as well as `lcsc` via `${KIPRJMOD}`.
- **Embedded symbols.** Embedded lcsc symbols are taken from a `kicad-cli sym upgrade` copy of the library, so they match the library exactly and ERC reports no `lib_symbol_mismatch`. The library file itself stays in the easyeda2kicad format, which `check_bom.py` parses.
- **Labels.**
  - Nets use global labels, and rails also use power symbols with the same name, so every net name is the spec name.
  - Local labels were tried. KiCad draws their text above the wire, where it collided with neighbouring global-label boxes at the 2.54 mm IC pin pitch.
  - Nets that are fully wired and named by one label use a local label. These are DAC_FL, DAC_FR, LED_A and LED_K.
- **Headphone channels.** They are four sheet files (`headphone_out_1..4`) built from one template in `layout.py`. One sheet reused 4× would rename the nets per instance (`/hp1/OUT_L`), so the spec names (OUT1_L, VOL1_L, …) and refs could not be kept.
- **Decoupling caps per channel**, assigned by number:
  - V_POS: C(6+n) 100 nF and C(38+n) 4.7 µF.
  - V_NEG: C(10+n) 100 nF and C(29+n) 1 µF.
  - The spec does not tie individual caps to a channel, so this is a placement choice for layout.
- **File format.** Files are written in the KiCad 9 schematic format (20250114). KiCad 10 opens them directly and upgrades them on save.

## Spec observations (not changed)
- None blocking. The spec is internally consistent: every pad is used once and the netlist matched on the first full build.
- `pot_pad_map` status still reads "confirm with the 3D render at Gate 3". That needs the PCB footprint render and belongs to the pcb-layout phase. It is still open.

## Known readability limitations
- The easyeda2kicad IC symbols keep their numeric pin order. For example, PCM2706C pins 1–16 are on the left and 17–32 on the right. Signal flow inside a sheet therefore relies on net labels rather than symbol orientation.
- The A3 sheets have generous empty space. Text is 1.27 mm, which is legible in the PDF at 100 % zoom.

---

# Rev B (Phase 3 v2, ADR-008): schematic designer notes

_2026-12-14, schematic-designer. Input for the Gate 3 re-review._

## Reproduce
`sh scripts/build_schematic.sh` (exit 0). Same five steps as rev A. `gen_schematic.py` is deterministic: two runs give byte-identical `hw/*.kicad_sch`.

## Results
| Check | Result |
|---|---|
| ERC (`--severity-all`, no exclusions, no rule overrides) | **0 errors, 0 warnings** |
| `compare_netlist.py` | **PASS, zero unexplained differences.** 233/233 spec nets match by REF.PAD set and name; 305 BOM parts placed with Value/Footprint/LCSC/MPN/Datasheet equal to the BOM; 53 spec no_connect pins (49 flagged, 4 jack SN footprint-only pads verified); symbol pins checked against footprint pads for all 350 components |
| `check_bom.py` | PASS (known stock warnings: pot 133, PCM2706C 195) |
| `gen_schematic.py` overlap checker | 0 overlaps |
| Rendered PDF | 13 pages, every page rasterised and viewed; fixes made for overlapping fields (BAT54C, SN74LVC1G17, toggle, CH334F, Q3), long titles past the title block, one label/power-stub short found by ERC (OPA1622 V+ stub crossing +INA) |

## Sheets (13 pages)
| Page | Sheet | Size | Content |
|---|---|---|---|
| 1 | root | A3 | block diagram, 12 sheet boxes in 4 columns (power, hub, sources, outputs), H1–H4 |
| 2 | usb_power | A3 | J1, J2, D1/D2, U1 USBLC6, FB1/FB2, U2 TPS2553 eFuse, U3 TPS2121 (aux-only) |
| 3 | usb_hub | A3 | U16 CH334F (rot 180: upstream left, ports right), Y2, U17 3V3_HUB LDO, U18 TPS2552, R51–R53 |
| 4 | power_rails | A3 | U4, U5, U6, U7 |
| 5 | sequencing_ui | A3 | D4/D5 diode-OR, R17/R47/R48, U19, U15 + U20 supervisors, D3 LED with Q1–Q3 |
| 6–9 | source_1..4 | A3 | row 1: hub port → 22R/pull-ups, crystal → PCM2706C → 74LVC125A → 22R I²S; row 2: PCM5102A (rot 180: I²S in left) → filter/attenuator → OPA1612 → 22R → SRCk |
| 10–13 | headphone_out_1..4 | A4 | (toggle + bleed R on 2–4) → pot → OPA1622 → jack |

Rev A sheet files `dac`, `usb_audio_bridge`, `ui_leds` were deleted. Sources and outputs are separate files, one per instance, because the refs and net names differ per instance.

## Additions beyond the spec
- **Test points TP1–TP41**, generated from the spec `test_points:` list. TP n is the n-th entry, and layout.py only places them. The 2 GND TPs (TP40 usb_power, TP41 power_rails) use `TestPoint_Loop_D2.50mm_Drill1.0mm` (THT wire loop, G3-09). All the others use `TestPoint_Pad_D1.5mm`. All TPs are `in_bom no`.
- **PWR_FLAGs** on GND, VBUS_F and V_AUX. As in rev A, these are the only nets whose power-input pins are fed only through passives or connectors.
- **Mounting holes H1–H4**: `MountingHole_3.2mm_M3`, NPTH, no net, `in_bom no`.
- **Power symbols** are now also used for V_BR and 3V3_HUB.

## Gate 3 findings closed
- **G3-02:** TPs come from the spec list, which now includes CP_OUT, Sk_BR_VDD ×4, VBUS_J2, 3V3_HUB, V_BR, HUB_OVCUR_N, SSPND_ANY and SUP2_SENSE. `compare_netlist.py` no longer has its own `TP_NETS`. It requires the TP multiset to equal the spec list exactly, with TP n on entry n, and the THT footprint on exactly the GND TPs.
- **G3-03:** every placed component has a non-empty Footprint, Datasheet, LCSC Part # and MPN. TPs and holes carry these values:
  - LCSC/MPN/Manufacturer = `n/a (not assembled)`.
  - Datasheet = `n/a (PCB test point, no part)` or `n/a (PCB mounting hole, no part)`. I did not use `~`, because KiCad drops it from the netlist, where it reads as empty.

  `compare_netlist.py` now fails on any empty field. One exception: the virtual `#PWR` and `#FLG` symbols keep an empty Footprint. They are not components, are not in the netlist and have no footprint. Their Datasheet is `~`.
- **G3-04:** `compare_netlist.py` is now strict:
  - Every spec no_connect pin with a symbol pin must carry an NC flag (netlist pintype `+no_connect`) and be alone on its net.
  - No other pin may be flagged or left unconnected.
  - A spec NC without a symbol pin passes only if the pad exists in the footprint file.
  - For every component, the symbol pins must be a subset of the footprint pads, and every pad without a symbol pin must be a spec NC (G3-04b).
  - G3-04c still applies: the generator and the checker read the same spec, so a PASS proves capture fidelity, not design correctness.
- **G3-08 readability:**
  - (a) Each IC has an auto-generated "decoupling (place at the pin)" note listing each cap with the supply pin(s) it decouples. The pins are taken from the spec; when a rail also feeds logic inputs, only the power pins are named. The caps sit in a row next to their IC.
  - (b) The title-block comment is shortened, and titles are kept short enough to stay inside the block.
  - (c) The output-sheet notes state that the pot switch pads SW1/SW2 are unpopulated.
  - (d) The root sheet still uses global labels and no sheet pins (accepted in Gate 3). Arrows and text show the interfaces.
  - Other readability changes:
    - Signal flow runs left → right. PCM5102A and CH334F are rotated 180° so their inputs face left.
    - Rails are drawn as power symbols at the top, and GND at the bottom.
    - Side supply pins on U19, the 74LVC125A, the OPA1612 and Q3 are turned into up/down power symbols.
    - R/C signal labels are vertical, so neighbours cannot collide.

## Pin types (`scripts/lcsc_pin_types.py`, from the datasheets)
- **CH334F** (WCH DS V2.91, table 1-3):
  - USB D± pins bidirectional.
  - XI, RESET#, OVCUR# and PSELF are inputs.
  - XO and PWREN# are outputs.
  - LED pins are bidirectional.
  - V5 and VDD33 are power_in. VDD33 is fed by U17 here.
  - NC pins are passive.
- **TPS2552:** same as TPS2553. FAULT is open drain and OUT is power_out.
- **SN74LVC1G17 DCK:** 1 NC, 2 A input, 3 GND, 4 Y output, 5 VCC.
- **74LVC125A** (Nexperia table 2): nOE and nA are inputs, nY are tri_state, GND and VCC are power_in.
- The XL-B1615OGW LED and the 2MD3 toggle are all passive. Their pin names only repeat the numbers, so they are hidden.
- BAT54C uses the stock `Diode:BAT54C` symbol (1 = A1, 2 = A2, 3 = K, matching the spec).

## Spec / BOM observations (not changed, no blocker)
- ~~`parts/bom_master.csv` descriptions stale for the second supervisor~~ (withdrawn, G3B-08a): the BOM already reads "U15 senses V_SYS (aux loss, MR = RAIL_EN), U20 senses V_USB (USB loss)" and "R29 on V_SYS, R54 on V_USB", which matches spec nets SUP_SENSE / SUP2_SENSE. No change was needed.
- The spec `symbols:` entry gives the D4/D5 symbol as `Diode:BAT54C` (stock), not lcsc. It is used as given.

## Gate 3 minors closed (2026-12-14, after the user's Gate 3 approval)
- **G3B-03 (project library):** census first. Placed `lcsc:` lib_ids in `hw/*.kicad_sch` = 22 symbols; lcsc footprints on placed instances = BOM `lcsc:` footprints = 3 (`RES-ADJ-TH_RK0971221XXX`, `SW-TH_2MD3T2B1M6RES`, `LED_XINGLIGHT_XL-B1615OGW_1.6x1.5mm`). All other ICs use KiCad stock footprints.
  - Removed 7 unplaced symbols from `lcsc.kicad_sym`: XL-A1615OGW, KT-0603R, 2N7002, SMAJ5.0A_C2925443, SN74LVC1G17DBVR, TYPE-C-31-M-12, NMJ6HCD2 (J1/J2 and the jacks use the stock Connector symbols). The 22 kept symbols are unchanged apart from the default Footprint field.
  - The kept symbols' default Footprint field now names the footprint actually used (the BOM/instance footprint). Before, 4 of them pointed to footprints that do not exist and the rest to the unused easyeda footprints, the trap mutation 7 showed.
  - Removed 20 unused footprints from `lcsc.pretty` (incl. QFN-24 EP2.8, both rejected LED footprints, SMA LS5.0). Removed the 3D models of the rejected parts only (XL-A LED, LED0603, QFN-24 EP2.8, SMA LS5.0). The models of real board parts (USB-C, jack, TQFP-32 …) stay in `lcsc.3dshapes` for MCAD use.
  - `SW-TH_2MD3T2B1M6RES` model path changed from a repo-relative path to `${KIPRJMOD}/libs/lcsc/lcsc.3dshapes/…` (it did not resolve from `hw/`).
  - `lcsc_pin_types.py`: dropped the entries for the removed symbols.
  - `check_bom.py` now warns on any lcsc symbol not placed, any lcsc footprint no BOM line uses, and any lcsc symbol default Footprint that does not exist. Against the old library it raises 31 warnings (7 + 4 + 20); against the cleaned one, none.
- **G3B-04c:** the root `sequencing_ui` block reads "in: S1..S4_SSPND, V_SYS, V_USB, 3V3_D, 3V3_A" (`layout.py`). Checked on the rendered page 1.
- **G3B-05:** `architecture.md` §6 steps 1–3 rewritten for rev B from the spec nets and the sequencing_ui note; the rev A caveat lines are gone.
- **G3B-06a:** `compare_netlist.py` compares Manufacturer with the BOM (mutation J1/J2 mfr → 2 diffs caught; restored).
- **G3B-07:** TPS2552DBVR pins renamed `~{EN}` / `~{FAULT}` (rendered with overbars on page 3).
- **G3B-08:** the stale BOM observation above is withdrawn; ADR-008 l.88 lists the sheets as built.
- Not done: G3B-09 (`LCSC Part` vs `LCSC Part #` library field name), optional.
- Results after the changes: `build_schematic.sh` exit 0, ERC 0 violations, `compare_netlist.py` PASS (350 components, 305 BOM parts, 233/233 nets, 53 spec NC pins), generator byte-identical on a second run; `check_bom.py` PASS (50 lines, 305 parts, 26 Extended; the 2 known stock warnings only).
