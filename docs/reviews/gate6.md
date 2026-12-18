# Gate 6 — Enclosure review (design-reviewer, round 1)

_Date: 2026-12-15. Reviewed (uncommitted): `mech/enclosure.py`, `mech/knob.py`, `mech/board_model.py`, `mech/render.py`, `mech/fit_check.py`, `mech/fit_check.md`, `mech/README.md`, `mech/out/*`, against `docs/requirements.md` R7.1–R7.3, `docs/project_brief.md` Phase 6 / Gate 6, `mech/interface.yaml` rev 3 (D1–D4) and the datasheets._

## Verdict: **NOT PASSED** — 0 BLOCKER, 0 MAJOR, 5 MINOR, 13 NOTE

The model is clean, reproducible and matches the board. My own measurements of the exported parts agree with the KiCad footprints and the datasheet axis heights to 0.000 mm. The gate fails only on MINOR items:

* tolerance stack-up and over-constraint at the front plate;
* jack-clamp hardware that has no source;
* interface.yaml is out of date;
* the fab board STEP has misplaced models.

All of these are cheap parameter or documentation fixes.

---

## 1 What I re-ran / measured myself

Scripts are in `/private/tmp/claude-502/s/284882086479/scratchpad/gate6/`.

| Check | Result |
|---|---|
| `.venv/bin/python mech/fit_check.py` | **exit 0**, 113 checks, 0 FAIL, 103 s. The regenerated `fit_check.md` is identical to the committed-for-review one (header aside). |
| Exports reproducible from `enclosure.py` (`openings.py`) | I rebuilt tray, lid, front plate and rear plate (`build_all()` + `to_print()`) and the knob, then compared each with `mech/out/*.step`. **Boolean symmetric-difference volume is 0.0000 mm³ for all 5 parts.** Each per-part STEP has the same volume as the same part in `hpa4_enclosure_assembly.step`. |
| Opening centres, read from the **exported** assembly STEP (mid-thickness slice, board frame = enclosure − (5, 3, 22.1)) | Jacks X 12.000/49.500/87.000/124.500, Z 8.140, Ø11.70. Pots X 25.750/63.250/100.750/138.250, Z −9.100, Ø7.30. Toggles X 35.000/72.500/110.000, Z 5.080, Ø5.25. USB-C X 75.000/135.000, Z 1.630, 13.0 × 7.0. LED X 90.000, Z 2.400, Ø3.30. Rear screws X 30/120, Z −15.6. |
| KiCad footprints (pcbnew API, `kicad_pos.py`, x = X + 100, y = 200 − Y) | J501 origin X 20.115 = 12.000 + 8.115 (pad T, as interface.yaml says). RV*01 X 25.75…138.25 (B.Cu, rot 180). SW*01 X 35.0/72.5/110.0. J1/J2 X 75.0/135.0 (origin Y 90.85). D3 X 90.0, Y 92.75. H1–H4 at (4.5/145.5, 28/89.5). **All within 0.000 mm of the openings and bosses.** |
| Axis heights vs datasheets | **Jack 8.14:** I re-read the Neutrik ST-NMJ6HCD2 drawing at 2:1. The 8.14 extension lines are the axis and the seating plane (230 px against 445 px for 15.67), so the axis is 8.14 above the PCB ✓. **Pot −9.10:** Alps RK097 drawing No. 2 gives axis 6.5 above the seating plane; −1.6 − 1.0 − 6.5 = −9.10 ✓. M7 × 0.75, LB 7, L1 20, flat 4.5 over l = 12 are also confirmed. **Toggle 5.08:** board STEP measures 5.07 ✓. **USB-C 1.63** = 3.26 / 2 ✓; I did not re-read the HRO drawing. |
| Hole sizes | Jack Ø11.7 = cut-out 11.4 [DS-NTK] + 0.3. Pot Ø7.3 = M7 + 0.3. Toggle Ø5.25 = 4.95 [DS-DW p.29] + 0.3. USB 13 × 7 ≥ Type-C overmold 12.35 × 6.5 + 0.3/side. All meet the brief's +0.3 rule; see G6-01 for whether +0.3 is enough. |
| Board STEP (`stepcheck.py`) | Designer's finding confirmed, see G6-05. |
| Print orientation, independently from the exported STLs (`stlcheck.py`) | All parts fit 160 × 94.8 or smaller on a 210 × 210 bed. Down-facing area steeper than 45° appears only in the allow-listed spots: tray 498.6 mm² foot-recess bridge at z 0.6 plus horizontal insert-hole crowns (z 8.0–8.5); front plate 92.6 mm² label floors at z 0.6 plus tab insert crowns; rear plate 32.8 mm² label floors; lid 25.4 mm² screw-hole crowns; knob 0. These agree with `fit_check.md` §5. |
| Heat-set inserts | ruthex RX-M3x5.7 table (via the 3DJake listing): hole 4.0, min wall 1.6, L 5.7. Walls: bosses (Ø9) 2.5, side/rear blocks 3.0 sideways and 2.0 above/below, front tabs 3.0/2.0 ✓. Hole depth 6.5 ≥ 5.7 + 0.8 ✓. |
| Screw engagement | Board M3 × 6 + washer: 6 − 1.6 − 0.5 = 3.9 mm in the insert. Lid and rear-plate M3 × 8 button head through 2.5 mm: 5.5 mm. Front-tab M3 × 8 countersunk through the 2.5 mm floor: 5.5 mm. Every screw is shorter than its 6.5 mm hole ✓. |
| Renders | I looked at all 11 PNGs in `mech/out/`. They match the model; labels read correctly from the front and the rear. |

---

## 2 Findings

### G6-01 MINOR — front-plate hole clearance is smaller than the tolerance stack

**Pots** (`enclosure.py:119`, `interface.yaml:200`):
* The pot axis is referenced to the board **bottom** through the 1.0 mm FR4 spacer. Jacks and toggles are referenced to the board **top**.
* So the pot-to-jack/toggle Z offset varies with board thickness ±0.16 [JLC-TOL] plus spacer ±0.1, i.e. **±0.26 mm**.
* The Ø7.3 hole on the Ø7.0 bushing gives only **0.15 mm** radial clearance.

**All holes, in X:**
* Pitch of the outer holes: 138.25 − 12 = 126 mm. Typical PETG shrink is 0.2–0.4 %, which is 0.25–0.5 mm over the plate against a dimensionally stable FR4 board.
* The THT parts also float in their holes: jack pins in Ø1.4, pot pins in Ø1.1.
* Radial clearances are jack 0.2 (drawing nose ≈ Ø11.3 against Ø11.7), pot 0.15, toggle 0.21.

**Effect:** eleven bushings must pass one plate at once. In the worst case the pot bushings bind, or the nuts pull the parts sideways on their solder joints.

**Fix:** every hole is covered by hardware (pot washer Ø12 / nut A/F 10, toggle lock washer + nut A/F 7, jack ferrule Ø15.7), so the holes can grow at no cosmetic cost:
* pots ≥ Ø7.8;
* toggles Ø5.6;
* jacks Ø12.0.

Keep the 0.2 mm alignment criterion on the hole **centres**. Update interface.yaml `panel_hole_diameter` first.

### G6-02 MINOR — the board + front-plate unit seats on two hard datums; the README's nut-tightening order locks the error in

**Vertical (`enclosure.py:333-334`, `344-351`):**
* The plate's bottom rim and both tabs rest on the floor top at Z −19.6, with zero designed gap.
* At the same moment the board rests on the 18.0 mm standoffs.
* The plate-to-board Z relation is frozen when the nuts are tightened in README step 4, before the unit goes into the tray. Any error is then forced out by the screws:
  * standoff height: floor top 2.5 and boss top 20.5 are not multiples of the 0.2 layer, so ±0.1 each;
  * plus the hole slop of G6-01.

**In X/Y:**
* The plate tabs are fixed to the tray by self-centring countersunk heads (`csk_hole_from_below`, `enclosure.py:149`).
* The board is fixed by 4 screws in Ø3.2 holes.
* The two chains meet only through the clamped panel parts, so the system is over-constrained.

**Fix (any of):**
1. README: fit the nuts and ferrules finger-tight in step 4, and tighten them only after step 5 (board screws and tab screws in). The nuts are on the outside, so they stay reachable.
2. Add a 0.3 mm gap under the bottom rim and the tabs, and replace the countersunk tab screws with pan head + washer in a Ø3.6–4.0 floor hole, so the tabs float.

### G6-03 MINOR — jack ferrule clamping relies on an unsourced 1.2 mm spacer; panel-hardware BOM unverified

The physics is right, and `interface.yaml:50` has it backwards. The NMJ6HCD2 drawing shows:
* the ferrule (head 3.74, threaded shank 5.79) screws **into** the jack nose (3.0 long);
* three 1.2 mm spacers.

So the panel stack must be **thicker** than the 3.0 nose, or the ferrule bottoms on the nose and the panel is not clamped. 2.5 + 1.2 = 3.7 works, and shank engagement is still ≈ 5 mm. `wall_why` ("front panel ≤ 3.0 mm because the nose is only 3.0 mm long") should be corrected.

The spacer itself is a problem:
* `README.md` BOM line "Neutrik spacer washer 1.2 mm … check it is supplied" has no part number.
* Distributor listings conflict on what ships with the jack. One lists "mounting nut included" only; another says a washer is included.
* The M7 × 0.75 pot nut and washer are also "check it is supplied with the Alps part" (LCSC C470545). M7 × 0.75 fine-pitch nuts are not a hardware-store item.

**Fix:**
* Make the jack spacer a printed part: a PETG ring, ID 11.7, OD ≤ 15.5, 1.2 thick, with a `jack_spacer` export in `enclosure.py`. Alternatively name a Neutrik part number.
* Confirm the Alps hardware on the LCSC listing or a sample. If it is not supplied, name a source for M7 × 0.75 nuts.
* Record both in interface.yaml `front_panel.parts.*.panel_side` and in the README BOM.

### G6-04 MINOR — `mech/interface.yaml` not updated, contrary to its own rule (`interface.yaml:27`)

The rule is "Any change here is made in this file first, then in the PCB and the enclosure script." The enclosure now differs from rev 3:

| Item | interface.yaml rev 3 | Enclosure now |
|---|---|---|
| Light-pipe axis | Z "~4" (`:273`) | Z 2.4 (`board_model.py:221`) |
| Jack spacer | "3 × 1.2 shown, UNVERIFIED" | 1 × 1.2 used |
| USB-C height | 3.26 still tagged UNVERIFIED (`:124`, `:258-260`, `:313`) | STATUS says verified |
| Front wall reasoning | `wall_why` (`:50`) | wrong, see G6-03 |
| Insert hole | "insert OD ~4.0-4.5 [ASSUME, Phase 6 picks the insert]" (`:106`) | Ø4.0 / ruthex M3 × 5.7 |

The enclosure also adds data interface.yaml does not have: the hardware stack (spacer 1.2, pot nut/washer, toggle lock washer), the tab positions and the rear blocks.

**Fix:** issue interface.yaml rev 4 with these values and their sources, then re-run `fit_check.py`. The enclosure reads the yaml, so this also proves nothing drifted.

### G6-05 MINOR — `out/fab/hpa4_revB.step` (Phase 5 deliverable) has misplaced jack, pot and toggle models (owner: pcb-layout)

Confirmed by importing the STEP (top copper at STEP Z 1.5792):

| Part | Where the STEP puts it | Datasheet |
|---|---|---|
| NMJ6HCD2 | bbox Z −12.14…+7.45; nose axis Z 0.00 | body 0…15.67, axis 8.14 |
| RK097 | bbox Y −15.56…15.25, Z −14.68…+1.34 (body pokes through the board); bushing axis −8.66 | −9.10 |
| 2MD3 toggle | bbox Y −6.16…17.29, Z −3.30…14.74 (case below the board, extends 17 mm back) | case 9.1 deep on a 0.51 standoff |

Only the toggle bushing axis (X, Z 5.07) is right. Cause:
* The footprints reference the easyeda2kicad `.wrl` files, and `kicad-cli` substitutes the same-named `.step`, whose origin differs.
* The KiCad renders use the VRML and are fine.

Anyone using the released STEP for their own enclosure will get the wrong part placement.

**Fix (pcb-layout, before Phase 7 release):** give the three footprints an explicit `.step` model entry with the correct offset and rotation. Alternatively re-export the STEP with corrected per-model offsets. Then check that the bounding boxes match the datasheet envelopes in `board_model.py`.

**Judgement on the replacement envelopes (`board_model.py`):** adequate for this fit check. Everything below differs by < 0.3 mm or lies far from any enclosure surface.

* **Jack:**
  * The body box 18.2 × 20.61 × 15.67 leaves out the rear part of the 23.53 overall length. Up to 2.92 mm is missing behind Y 20.11. It is inside the FP courtyard (Y 23.5) and > 30 mm from any enclosure part.
  * The nose envelope Ø11.0 is **not** conservative: the drawing scales to ≈ Ø11.3. It is still inside the Ø11.7 hole (G6-01).
  * Ferrule Ø15.7 agrees with the drawing (A/F 11 hex, flange ≈ 15.7).
* **Pot, toggle, USB-C box (8.94 × 7.30 × 3.26), U3/U5/U501–U801 boxes and spacers:** consistent with the datasheets and the footprints.
* **USB-C THT shell pegs** under the board are not modelled. The nearest tray feature is the rear block at X 115–125, Z ≤ −11.6, far from J1/J2, so no effect.

---

### NOTES (no gate impact; fix if convenient)

- **N1 Toggle labels "1 / M / n"** (`enclosure.py:370`).
  * Pads 1-2-3 are at X +2.54 / 0 / −2.54 (pcbnew: SW601 pad 1 at X 37.54), and the netlist puts .1/.4 = SRC1 and .3/.6 = SRCn.
  * With the usual toggle convention (the lever closes the common to the terminal on the *opposite* side), lever left (−X, seen from the front) gives 2-1 = source 1. The designer's labels (1 on the left) are therefore consistent. They still must be checked on a sample, as `netlist_spec.yaml:39` requires.
  * "M" for the centre-off position is not defined anywhere the user sees. R7.2 asks only for "1 / 2" etc. Consider "0", "OFF" or a dot.
- **N2 Light pipe** (`enclosure.py:123`, README step 7).
  * A Ø3.3 hole for a Ø3.0 rod is held only by glue.
  * Nothing keys the 45° face rotation, and the 3.25 mm inner end overhangs the LED.
  * Consider a Ø3.1 press fit, or a D-flat on the rod and hole, so the 45° face is keyed.
  * The LED height 0.6 is assumed (gap 0.3).
- **N3 Knob retention.** The D-bore at +0.15 is a slip fit, with no grub screw or crush ribs (`knob.py:28`). Whether it holds depends on the printer. Consider 3 small crush ribs in the bore. Self-positioning by bottoming on the shaft tip at 1.5 mm from the bushing is good.
- **N4 Thermal.**
  * Dissipation is ≈ 2.2 W from aux at 32 Ω full load (power_budget.md: 441 mA × 5 V), plus the USB side.
  * A sealed 0.074 m² box at h ≈ 5 W/m²K gives ΔT ≈ 7 K, well inside the 45 °C internal assumption. R7.3 asks only for "vents", and that is met.
  * The power block (U4/U5/U6/U7/U3 at X 143.5, Y 45–78) lies outside the floor (X 30–120) and lid-top (X 27–123) vent fields. Only the right lid side vents are near it, and they are 28 mm above the board. Extending the top vents to X ≈ 145 would cost nothing.
- **N5 USB-C cables.**
  * The receptacle face is 2.5 mm behind the outer face, so a plug overmold larger than 13 × 7 cannot seat.
  * Type-C spec plugs (≤ 12.35 × 6.5) are fine, but many power-adapter cables are thicker.
  * Optional: a 1.5 mm deep 15 × 9 counterbore from outside, which leaves 1.0 mm of wall. Otherwise state "Type-C-compliant cable" in the README.
- **N6 Assembly STEP labels.** In `hpa4_enclosure_assembly.step` all four knobs are labelled `knob_4` (shared TShape, `enclosure.py:487-490`). Cosmetic. Use `copy.copy` per knob.
- **N7 Zero-gap sliding fits.** These are coincident by design and pass the 0-volume check, but in print a +0.1 mm bulge makes them tight:
  * lid inner face against the side blocks (X ±152.5);
  * rear plate inner face against the rear blocks (Y 94.5).
  
  Add a 0.5 mm × 45° lead-in chamfer on the block top edges, or 0.1 mm relief.
- **N8 Front-tab insert holes.** They leave a 0.5 mm end cap (tab 7.0, hole 6.5, `enclosure.py:98`, `350`). That is about one extrusion line in print orientation. It carries no load, but the insert must be pressed flush from below or the plate will rock on the floor.
- **N9 Requirement wording.** R7.3 says "embossed labels"; the design debosses them 0.6 mm into the bed face. The brief allows either, and debossing is the right choice for a bed-face print. Record it as the interpretation, or ask the user.
  * The 3.5 mm toggle text is bold Arial, with strokes of about 0.5 mm. On the first layers this may fill in from elephant-foot. Check legibility on the first print or go to 4–4.5 mm.
- **N10 R7.2 "4 knobs labelled 1–4".** There is one number per group, above the jack. The knob is 13.75 mm right of and 17.2 mm below its jack. Toggle n sits closer in X to knob n−1 (9.25 mm) than to its own jack (14.5 mm), although its "1 · n" legend disambiguates it. A debossed group line or bracket would make the grouping obvious.
- **N11 Ergonomics** (assumptions marked ASSUME).
  * Toggle lever to a Ø20 plug handle: 2.55 mm. The lever can be worked from the knob side (7.6 mm).
  * A right-angle 6.35 mm plug must be turned upward, or it hits the knob below.
  * Knob to knob: 22.5 mm edge to edge ✓.
  * Knob 8.5 mm above the table with feet ✓.
- **N12 Clamping on PETG.**
  * The board is clamped onto the insert faces: the insert must be flush, not sunk.
  * The panel nuts clamp PETG and will relax. The toggle has a lock washer; the pot has only a flat washer.
  * A drop of low-strength threadlocker on the pot nuts would help. The pots are soldered, so they cannot turn even if a nut loosens.
- **N13 Rear-plate Z datum.** Nothing stops the rear plate in Z except the bench surface (README step 6 says "rests on the rear blocks", but it does not touch them vertically). This works if the feet go on after assembly, as the README order has it. Reword step 6.

---

## 3 Requirement / gate checklist

| Item | Status |
|---|---|
| R7.3: ≈ 160 × 100 × 80, 220 bed, PETG, M3 heat-set inserts, vents, foot recesses, labels | ✓. Labels are debossed (N9). |
| R7.2: front 4 jacks + 4 knobs "1–4", toggles "1 / 2", "1 / 3", "1 / 4" | ✓ with N1/N10. OUT1 → J501 at the far left (X 12) seen from the front, label "1" ✓. |
| R7.2: rear "USB" (J1, X 75) and "5V DC" (J2, X 135) | ✓. Reads correctly in `render_rear.png`. |
| R7.1: LED visible | Light pipe to rear (D3 decision) ✓, N2. |
| Brief: walls ≥ 2.4, overhangs ≤ 45°, +0.3 holes, bosses, standoffs, ≥ 2 mm to tallest parts | ✓ (G6-01 asks for more than +0.3). |
| Gate 6: zero interference | ✓ (re-run). |
| Gate 6: openings within 0.2 mm of connector centres | ✓ (0.000, measured independently on the exported STEP). |
| Gate 6: design-reviewer sign-off | **Withheld** until G6-01…G6-05 are closed. |

## 4 Re-review needs

1. interface.yaml rev 4 (G6-04).
2. Changed hole diameters and the jack spacer part (G6-01/03).
3. README assembly order (G6-02).
4. A re-run of `enclosure.py` and `fit_check.py` with exit 0.
5. pcb-layout's corrected board STEP (G6-05). If that is deferred to Phase 7, it must be recorded in STATUS as a release blocker.

Sources consulted:
- [Neutrik ST-NMJ6HCD2](https://www.neutrik.com/media/8582/download/st-nmj6hcd2.PDF?v=3)
- [Alps RK097 catalog (Update 2510)](https://tech.alpsalpine.com/cms.media/product_catalog_rv_01_rk097_en_d953249ce7.pdf)
- [ruthex M3 × 5.7 listing (3DJake)](https://www.3djake.com/ruthex/threaded-insert-m3-100-pieces?sai=15206)
- Supply-scope listings for the jack: [Canford NMJ series](https://canford.co.uk/NEUTRIK-JACK-SOCKETS-NMJ-series-Panel-type), [Pacrad](https://www.pacrad.com/neutrik-jack-14-stereo-switched-pcbh-chrome-nose-nut-nrj-wb.html), [onlinecomponents](https://onlinecomponents.com/en/productdetail/neutrik/nmj6hcd2-11967581.html)

---

## 5 Round 2

_Date: 2026-12-15. Re-reviewed: `mech/interface.yaml` rev 4, `mech/enclosure.py`, `mech/knob.py`, `mech/board_model.py`, `mech/fit_check.py`, `mech/README.md`, `mech/out/*`, `scripts/gen_pcb.py` (MODEL_BY_FP, set_pot_models), `scripts/apply_3d_models.py`, `scripts/export_fab.sh`, `hw/hpa4.kicad_pcb`/`.kicad_pro` (diff against HEAD 06437d7), `out/fab/hpa4_revB.step`. My scripts are in `/private/tmp/claude-502/s/404223162125/scratchpad/g6r2/`._

### Verdict: **PASSED** (0 BLOCKER, 0 MAJOR, 0 MINOR, 11 open NOTE)

All five MINOR findings are closed. Every claimed change was checked against the files and outputs, not taken from the change list. The open NOTEs do not block the gate. Two of them need a 🧑 decision from the user (N1 and N9). One must be handled before the Phase 7 release (N14).

### 5.1 What I re-ran / measured

| Check | Result |
|---|---|
| `.venv/bin/python mech/enclosure.py` | exit 0, 144 s, all parts valid. Volumes: tray 40.7, lid 66.7, front plate 32.7, rear plate 33.1 cm³. These match the STLs that were there before my run. The STEP md5s changed, but only the header timestamps differ. |
| `.venv/bin/python mech/fit_check.py` | **exit 0, 123 checks, 0 FAIL** (110 s). This agrees with the orchestrator's count. |
| Openings on the **exported** `hpa4_enclosure_assembly.step` (mid-thickness slices) vs pcbnew footprint positions | Jacks X 12.000/49.500/87.000/124.500 (= pad-T X − 8.115), Z 8.140, Ø12.00. Pots X 25.75…138.25, Z −9.100, Ø7.80. Toggles X 35.0/72.5/110.0, Z 5.080, Ø5.60. USB-C X 75/135, Z 1.630, 13.00 × 7.00. LED D-hole X 90.0, 3.30 wide × 2.90 high (= 1.65 + flat 1.25, so the axis is 2.40). Rear screws X 30/120, Z −15.6. **Every Δ = 0.000 mm.** The front plate has exactly 11 holes, so the round-1 tab holes are gone. Knobs are labelled knob_1…knob_4 (N6). |
| DRC: `kicad-cli pcb drc --exit-code-violations --schematic-parity hw/hpa4.kicad_pcb` | **exit 0**: 0 violations, 0 unconnected, 0 parity issues. Board SHA-256 = `cda5009b…`, which matches `out/fab/board_sha256.txt`. |
| Fab outputs vs HEAD | `git diff`: all 13 Gerber/drill files differ **only** in the `CreationDate`/`date` lines. The `.kicad_pcb` diff contains only `(model …)` entries. In `.kicad_pro`, only the netclass list order changed; I parsed the JSON and the classes are identical as a set. BOM/CPL are unchanged. |
| STL print checks (my own STL reader) | All parts ≤ 160 × 94.8 on the bed. Overhang > 45° only at: front plate 130.1 mm² of label floors at z 0.6 (up from 92.6 because of the 4 mm toggle text; there are no tab crowns any more); rear plate 32.8 mm² of label floors; tray 498.6 mm² foot-recess bridge plus insert crowns; lid 25.4 mm² of Ø3.4 crowns. Knob 0, including the rib cone lead-ins (63°). Jack spacer ring 0. |
| Renders | I looked at all 11 PNGs. Front: "1 M 2/3/4" reads correctly, and the jack, pot and toggle holes are all covered by hardware. Rear: "5V DC" and "USB" read correctly. Sections: the ring and ferrule sit on the panel, the bottom rim visibly clears the floor, and the D-bore and ribs are visible. Bottom: the vents end before H2/H4. |

### 5.2 Disposition of the findings

**G6-01 — CLOSED.**
* The holes are jack 12.0, pot 7.8 and toggle 5.6. `enclosure.py:128-130` reads them from `interface.yaml` `panel_hole_diameter`, and I confirmed the sizes on the exported STEP.
* My own hardware-coverage check, worst case with the hole offset by the full radial play:
  * Jack: the Ø15.7 ferrule screws into the nose, so it is concentric with the nose. 7.85 − 0.35 = 7.5 > 6.0. The ring (Ø15.5) gives at least a 1.2 margin.
  * Pot: nut flat 5.0 − (3.9 + 0.5) = 0.6.
  * Toggle: 3.5 − (2.8 + 0.385) = 0.315.
* These agree with `fit_check` §3. When the optional pot nuts are omitted, the 0.4 mm ring around the bushing is visible but sits behind the knob (see N15).

**G6-02 — CLOSED.**
* The front plate has no tabs, no floor screws and no floor holes. `PLATE_FLOAT` 0.3 is in `enclosure.py:339`.
* `fit_check` 4c measures front plate ↔ tray 0.20 mm and front plate ↔ lid 0.20 mm.
* The assembly order is the same in all four places: README §Assembly 3→4→5→6→7→8, `interface.yaml` `fastening.order`, the `enclosure.py` docstring, and `fit_check` §6. All four have feet first → nuts finger-tight → board screwed → nuts tightened → rear plate → light pipe → lid. There are 10 inserts in the yaml, the README BOM and the model (4 + 4 + 2).
* **What holds the plate bottom against plug loads:**
  * Rearward (plug insertion): the plate's outer slab (Y −3.0…−0.5) sits 0.2 mm in front of the floor's front end face (Y −0.3, Z −22.1…−19.6). A rearward push on the lower plate closes 0.2 mm and then bears on the floor, which is a hard backstop.
  * Forward (plug withdrawal): nothing at the bottom. The load goes through the clamped parts (ferrules, toggle nuts, pot nuts if fitted) to the soldered bodies and the 4 board screws, and through the top V-key to the lid.
  * The insertion force itself acts inside a closed clamp loop (ferrule → ring → plate → jack face). It reaches the board through the jack's own pins, which is how a PCB-mount panel jack is meant to work.
  * I judge this adequate for a desktop unit. It is the normal "floating panel held by its connectors" arrangement.
* One README wording error remains (N16).

**G6-03 — CLOSED.**
* The printed ring is `make_jack_spacer()` → `mech/out/jack_spacer.{step,stl,3mf}`: ID 11.7 / OD 15.5 / 1.2. I verified this from the STL: 15.5 × 15.5 × 1.2, watertight, no overhang.
* Its wall is 1.9 mm (about 4 lines), which is printable.
* The stack is 2.5 + 1.2 = 3.7 > nose 3.0. The ring's ID clears the 0.5 mm of nose that projects into it.
* The panel-side hardware is recorded in `interface.yaml` (`jack/pot/toggle.panel_side`) and in the README BOM.
* The pot M7 nuts are now "optional, buy separately". That honestly records that their supply is unverified, and the panel is retained without them. The mechanical consequence is N15.

**G6-04 — CLOSED.**
* rev 4 contains every item from the round-1 table:
  * light-pipe axis 2.4 with a [CALC] (`:312-314`);
  * the spacer ring;
  * USB-C 3.26 verified [DS-HRO], and the open item closed;
  * `wall_why` corrected;
  * insert [INS] ruthex M3 × 5.7;
  * `panel_side` for all three parts;
  * a new `fastening:` block;
  * the D-flat light pipe.
* `board.*`, `mounting_holes.positions` and every part axis are unchanged, so the PCB is untouched. This is consistent with the board diff.
* `fit_check` passed after the yaml change, so nothing drifted. Small stale text remains (N17).

**G6-05 — CLOSED (with N14 for the release).** I measured cylinder axes and solids in the new `out/fab/hpa4_revB.step` myself (board top = STEP Z 1.5792):

| Part | Measured | Datasheet / interface.yaml |
|---|---|---|
| NMJ6HCD2 | nose Ø10 axis Z **8.14**, Y −3.0…−0.5; body X ±9.1, top 15.59; pins to −4.00 | 8.14, 18.2 wide, 15.67, pins 4.0 ✓ |
| 2MD3 toggle | bushing axis Z **5.07**, Y −6.08…−0.49; case 8.13 wide, top 9.64; lever Y −11.63, horizontal | 5.08, 5.59 bushing, 9.65 ✓ (the compound bbox Z 14.74 is OCC bbox padding; no solid is above 9.64) |
| RK097 | shaft axis Z **−9.16**; body bottom −14.01; pins top +0.84 | −9.10, −13.95, +0.90 |
| HRO USB-C | X 70.53…79.47, Y 86.60…**94.50**, top **3.25**, pegs down to −0.85 (inside the 1.6 board) | 8.94 wide, face 94.5, 3.26 ✓ |

* **Pot −9.16 is acceptable for a release STEP.**
  * The whole model sits 0.06 low: the axis, body bottom and pin tops all shift by the same 0.06, which comes from `POT_STEP_SEAT` 0.5 being an estimate.
  * That is a quarter of the real board + spacer stack tolerance (±0.26) and well inside every hole clearance.
  * Changing `POT_STEP_SEAT` to 0.44 would make it exact if pcb-layout touches the table again. This is optional.
* The real residual issue with that model is different: see N14.
* `export_fab.sh` now requires zero missing models. The "4 VRML-only" assertion still holds for the pot spacers. The script's PASS and the identical Gerbers are confirmed above.

### 5.3 Judgement on the fit_check changes

* **USB-C vendor model excluded (`board_model.py` ENVELOPE_ONLY_PREFIXES) — legitimate.**
  * The model's lowest point is Z −0.85, inside the board, so its shell pegs cannot come closer to the H4 boss than the PCB itself, which is an intended contact.
  * Its front face (Y 94.50) and width (8.94) equal the datasheet envelope, which is still checked: rear_plate ↔ usb is an intended contact of 1.87 mm to the opening edge, and tray ↔ J2 is 2.21.
  * The < 2.0 hits that triggered the exclusion came from the vendor solid being categorised as a non-mating "smd" part. They did not come from a real approach.
  * Cleaner alternative (NOTE): give the vendor solid category `usb`/`topside` instead of dropping it, so the check still sees it.
* **Floor-web check skips foot ↔ boss pairs — legitimate.**
  * The foot recess is cut 0.6 deep into the underside, and the boss stands on the top. Under the overlapping H3/H4 bosses 1.9 mm of floor remains.
  * The boss insert hole and run-out end at Z −11.1, 8.5 mm above the floor.
  * The vent ↔ boss and vent ↔ foot pairs are still checked.
* **Floor vents stopped at X 132 — legitimate.** The minimum web is now 6.44 mm (vent 132 ↔ H2 boss). The power block is served by the lid-top vents, which now run to X 147 (N4).

### 5.4 New since round 1

* **Knob crush ribs:**
  * 3 × Ø0.8 ribs at 210/270/330°, crest Ø5.65.
  * My own calculation agrees with `fit_check`: 0.10…0.14 mm interference on a nominal shaft (Ø6.00 / flat 4.50).
  * At the shaft's flat tolerance (4.4) the shaft can move 0.15 toward the bore flat. The 270° rib then reaches **0.0** interference and the 210/330° ribs ≈ 0.07, so retention still exists, just less.
  * The `fit_check` note ("Ø5.95 loses 0.025") covers only the diameter tolerance. Check the grip on the first print. The STL shows no overhang.
* **Light-pipe D-flat:** hole flat 1.25 / rod flat 1.15 above the axis, 0.1 clearance. Measured on the STEP (2.90 high). It keys the 45° face. **N2 closed.**
* **Toggle text:** 5.6 pt Arial Bold → 4.0 mm cap height, row 8.5 above the toggle axis. It is legible in `render_front.png`, and the extra 37 mm² of label floor is allow-listed. **N9 legibility part closed.**
* **Lid-top vents to X 147:** 16 slots. The last slot centre is at X 147 with a 3.0 width, so its edge is at 148.5, 4.0 inside the lid inner face (152.5). The lid's overhang total is unchanged. **N4 closed.**

### 5.5 NOTEs (round 1 status + new)

| # | Status | Remark |
|---|---|---|
| N1 toggle "1 M n" | **open 🧑** | The polarity convention is still consistent with the pads (SW601 pad 1 at X 37.54). "M" (mute = centre-off) is not defined anywhere the user sees, and R7.2 says "1 / 2". The user should choose "1 M 2", "1 · 2", "1 0 2" or "1 OFF 2". The lever-side polarity still needs a sample check. |
| N2 light pipe | closed | D-flat key (5.4). |
| N3 knob retention | closed | Crush ribs. Check the grip at the minimum flat tolerance on the first print (5.4). |
| N4 thermal | closed | Lid-top vents to X 147. |
| N5 USB-C cable overmolds | open | The README still does not say "Type-C-compliant cable (≤ 12.35 × 6.5 overmold)". This is a one-line fix. |
| N6 knob labels | closed | knob_1…knob_4 in the STEP. |
| N7 zero-gap slides | closed | `LEAD_IN` 0.5 × 45° on the side- and rear-block top edges (`enclosure.py:256-263`). |
| N8 tab end cap | obsolete | Tabs removed. |
| N9 embossed vs debossed | **open 🧑 (record only)** | Debossed 0.6 mm is the right choice for a bed-face print. The user should accept it as the interpretation of R7.3 "embossed". |
| N10 group legibility | open | No group line or bracket yet. Optional. |
| N11 ergonomics | info | Unchanged. |
| N12 PETG clamping | closed | README step 3 (inserts flush) and step 5 (snug, threadlocker). |
| N13 rear-plate Z | closed | README step 6 reworded. |
| **N14 release STEP pot model (new)** | open, **Phase 7 release item** | Its *position* is now right. The model itself is the generic `RK0971221XXX`, which has three problems for anyone designing their own enclosure or knob from the release STEP: (a) the shaft is **14 mm** from the mounting face (tip Y −14.51), against L1 = 20 for RK09712200HA; (b) it includes a hex nut A/F 12 × 3 (Y −6.23…−3.23) and a Ø11 × 1.6 washer at Y −2.63…−1.03, **inside the front-panel plane**; (c) a 0.3 mm-radius feature runs back to Y 15.3 under the body. Fix (pcb-layout): substitute a model with L1 = 20 and no hardware, or at minimum state in `out/fab/ORDER_NOTES.md`/README that the pot model is indicative (shaft 14, hardware drawn) and that `mech/board_model.py`'s envelopes are authoritative. Record this in STATUS. |
| **N15 optional pot nuts (new)** | open | Without the M7 nut, a rearward push on a knob is taken only by the pot's 6 soldered pins. The pot face rests on the panel only for forward pulls, and the FR4 spacer carries nothing in Y. The nuts should be fitted if at all obtainable. The vendor model suggests the Alps hardware is a nut A/F 12 × 3 rather than the assumed A/F 10 × 2; both clear the knob (3 mm gap) and the neighbouring parts. A real sourcing line (part number) is still missing (`interface.yaml` `open_items`). |
| **N16 README step 4 wording (new)** | open | "The plate must still be able to settle **on the floor** while the board seats on the standoffs" contradicts the float concept: the rim must stay 0.3 *above* the floor. Reword it to "…able to settle relative to the board while the board seats on the standoffs; do not push the plate down onto the floor". Otherwise a builder may tighten the nuts with the plate pressed onto the floor. That is harmless (it is within hole play), but it is not what the model checks. |
| **N17 interface.yaml stale text (new)** | open | Three items: (a) `enclosure.assembly_concept.proposal` (`:75-77`) still says the PCB is "first bolted to both panel plates", while the rear plate is fitted afterwards (`fastening.order`); (b) `rubber_feet` says "0.5 mm recesses", but the model uses Ø12.6 × 0.6; (c) `meta.date` is still '2026-12-14' under the rev 4 header. |
| **N18 standoff pattern vs PETG shrink (new)** | info | The boss pattern 141 × 61.5 shrinks 0.3–0.5 mm against the FR4 board, while the Ø3.2 holes give ±0.1. The 18 mm Ø9 PETG bosses flex enough to absorb this when the screws are started, so no change is needed. If the screws do not start, use slicer XY shrink compensation rather than scaling. (The README's "do not scale" refers to model scaling; consider making that wording precise.) |
| **N19 fit_check cosmetics (new)** | info | (a) Lid crowns are allow-listed as "horizontal Ø3.4 insert hole", but they are screw clearance holes. (b) The USB-C vendor model would be better re-categorised than excluded (5.3). |

### 5.6 Gate checklist (round 2)

| Item | Status |
|---|---|
| R7.1–R7.3 | ✓. Same as §3; N1/N9 are user wording/interpretation decisions. |
| Zero interference / insertion paths | ✓ (re-run: 0 FAIL, 0 collisions on 3 paths) |
| Openings within 0.2 mm | ✓ (0.000 on the exported STEP, all 16 openings) |
| Fab outputs unaffected | ✓. DRC 0/0/0 with parity; Gerbers and drills identical except timestamps; board SHA matches. |
| Design-reviewer sign-off | **Given for Gate 6.** N14 must be resolved or documented before the Phase 7 release. 🧑 N1 (toggle legend) and N9 (debossed = "embossed") need the user's answer before the front plate is printed for keeps. |

## 6 Post-gate delta (user changes 2026-12-15)

Scope: the uncommitted delta against HEAD `85a3f26` (`git diff`). It contains two changes the user asked for: (1) enclosure height 80 → 65 mm, taken off the top (`interface.yaml` rev 5, R7.3); (2) toggle legend "1 OFF n" (R7.2, N1). Changed sources: `mech/interface.yaml`, `mech/enclosure.py`, `mech/fit_check.py`, `mech/README.md`, `docs/requirements.md`, `docs/STATUS.md`. All `mech/out/*` exports were regenerated. No board-side file changed.

**Verdict: PASS.** The Gate 6 sign-off stands for the changed design. No BLOCKER or MAJOR finding. I found one MINOR (stale "80" in the enclosure-designer agent prompt and the brief) and several NOTEs.

### 6.1 What I re-ran / inspected

| Item | Result |
|---|---|
| `.venv/bin/python mech/fit_check.py` (re-run by me, 109 s) | **124 checks, 0 FAIL**, exit 0. The regenerated `fit_check.md` is identical to the orchestrator's except for the run time. |
| Export freshness | All STL/STEP/3MF were written at 11:36:24–33 and the renders at 11:37–11:38. `enclosure.py` and `fit_check.py` were last saved at 11:36:20, so the exports are newer. `interface.yaml` was saved later (11:40:54), but the exported geometry matches its values (H 65, lid_inner_Z 40.4; see below), and `fit_check` reads the yaml itself. I conclude the later edit was text-only (the `labels:` wording and the rev header). |
| STL spot-check (my own binary parse: bounding box and signed volume) | front_plate 160 × 65 × 7.5, 26.5 cm³; rear_plate 160 × 65 × 7.5, 27.0 cm³; lid 160 × 94.6 × **62.5** (= Z1 42.9 − floor top −19.6), 59.7 cm³; tray 160 × 94.8 × 20.5 (unchanged); knob and jack spacer unchanged. All are positive volumes, and every part fits the 210 × 210 usable area of the 220 bed. |
| Renders | `render_front.png`, `render_iso.png`, `render_iso_open.png`, `render_section_jack.png`, `render_section_pot.png` |

### 6.2 Height 80 → 65

* **Derivation is parametric.** `Z1`, `LID_IN_Z`, the plate top rims (`zt1 = LID_IN_Z − FIT`) and the lid V-rib (`z_apex = LID_IN_Z − FIT − KEY_DEPTH`) all follow `interface.yaml`. The only hard-coded Z values that depended on the height were the side-vent band and the name position, and both were moved. I grepped `enclosure.py` for other absolute Z constants and found only `SIDE_RIM_Z0 = 3.0`, which is board-relative.
* **Top clearance:** jack top Z 15.67 against lid inner 40.4 leaves **24.73 mm** (fit_check §2). `height_limits.top_max_component_height` 30 still leaves 10.4 for ribs and vents. The rear-plate top rim (now Z 38–40) is still far above every rear part (USB-C ≈ 3.3, light pipe).
* **Lid V-key:** the sections at X 49.5 and 63.25 show both V-grooves engaged at the new height. fit_check confirms front plate ↔ lid 0.20 mm with no contact (§4), and all 3 insertion paths show 0 collisions over dz 0.3…90 (§6). **The V-key still works.**
* **Side vents** Z 13–31, Y 24–72: they still end 9.4 below the lid inner top, as before. They cross no rim: the plate side rims sit at the plate Y positions, outside Y 24–72. They clear the front jacks (body Y ≲ 19) and lie on the side walls (X ±2.5 outside the board), so they cut into nothing. They now sit level with the top-side parts, which helps cross-flow rather than hurting it.
* **Bed:** lid 160 × 94.6 × 62.5, plates 160 × 65 × 7.5. All pass; the lid is lower than before, so its print is faster and less tall.
* **Thermal:** the box surface is 0.0736 → 0.0658 m² (−10.6 %). The internal dissipation is ≈ 1.96 W (441 mA × 5 V minus 0.25 W into 8 × 32 Ω at 1 Vrms). For a sealed box (vents ignored) with h = 6…10 W/m²K, the wall rise is 3.0…5.0 K (was 2.7…4.4 K), so about +0.3…0.5 K. `power_budget.py` assumes 45 °C inside, which still covers a ≈ 35 °C room with margin. The hottest part (+LDO) is 78 °C against 125 °C, so the result is insensitive to this change. **No action needed.**

### 6.3 Toggle legend "1 OFF n"

* **Geometry (my numbers, Arial Bold 5.0, measured with build123d):** cap height 3.59, stem width ≈ 0.70 mm, "OFF" 9.55 × 3.70. Around each toggle: "1" spans X −5.39…−3.81, "n" spans +3.4…+5.8, both at Z +5.7…+9.3, and "OFF" sits at Z +10.15…+13.85. The vertical gap from "OFF" to the side labels is **0.85 mm**, so that pair is also near its 0.8 limit. The nearest nut corner is 2.6 mm from the side labels. The lever (Ø2.6, ±12° in X) stays at Z ≈ 0 and never covers a label.
* **The `fit_check` "front labels" check is correct for what it claims.** It uses axis-aligned glyph boxes (conservative against the real outlines) and circles for the ferrule (r 7.85), the toggle-nut corner (r 4.04) and max(pot-nut corner, knob r 7.5). It also checks the Z edge band and label-to-label distances, with the two thresholds kept apart correctly. The positions come from the same `toggle_labels()` that cuts the plate, and `text_on_front` is centre-aligned like the boxes, so check and model cannot drift. Its worst case, 1.16 mm from "4" to the jack-4 ferrule, matches my hand calculation (≈ 1.05–1.2, depending on the exact glyph width).
* **Is the check sufficient? Yes for fit; two gaps (NOTE G6D-N2):** (a) it checks only the plate's Z edges, not its X edges. Today the labels are ≥ 15 mm from the X edges, so this matters only for future edits. (b) It tests against the ferrule and not the Ø20 plug handle (an assumption). In a straight front view, a plugged-in handle covers about 1 mm of the inner edge of the "n" glyph. The jack numbers already had the same 9.35 mm radial position at Gate 6.
* **Legibility (render_front / render_iso):** the arc reads naturally as "1 ‹lever› n" with "OFF" over the lever, and the eye pairs it with the toggle rather than with the jack. The "n" digit sits next to jack n's own number. That is semantically right (source n = the output's own source), but it puts two identical digits within ≈ 10 mm. That is acceptable and needs no change.
* **Print quality:** a 0.6 mm (3 × 0.2 layers) deboss on the bed face with a 0.70 mm stem and a 0.4 nozzle is printable. The cavity floors bridge ≤ ~1 mm (allow-listed, 137.9 mm²), and the counter islands ("O", "4", "A") print on the bed. The risk is **elephant's foot**: it can narrow the 0.7 mm cavities and fill the "OFF" counters on layer 1. The fix is the slicer's elephant-foot compensation (≈ 0.1–0.15 mm), or a 0.15 mm first layer on a smooth/textured PEI sheet. That is a README print note, not a model change (**NOTE G6D-N3**). 3.6 mm cap Arial Bold is at the usual lower bound for FDM panel text (≈ 3 mm). With no colour fill, a deboss reads only by shading; a textured-sheet face or a wax/paint fill would help (optional).
* **Documents:** R7.2, `interface.yaml` `labels:`, the README and STATUS all agree on "1 OFF n" and on lever left = 1 / centre = OFF / right = n. The sample check of which side is source 1 (netlist_spec toggle_positions) is still open, as at Gate 6. **N1 is closed** by the user's decision.

### 6.4 Stale-value grep (whole repo, excluding `out/`, `mech/out/`, `.git`, `.venv`)

I grepped for 80 / 55.4 / 57.9 / 75 / 77.5 in a height context. Hits on PCB coordinates, ppm values, etc. are irrelevant and not listed.

| # | Sev | File:line | Finding | Fix |
|---|---|---|---|---|
| G6D-M1 | MINOR | `.claude/agents/enclosure-designer.md:7`, `docs/project_brief.md:10, 39, 229` | They still say "~160×100×80". The agent prompt is what the next enclosure-designer run reads, so it could re-introduce 80 against R7.3. The brief is the user's original input. | Update the agent prompt to "~160×100×65 (R7.3)". Leave the brief as the historical input, or add "(R7.3 now 65)"; that is the user's call. I did not edit either file (reviewer scope). |
| G6D-N1 | NOTE | `mech/enclosure.py:61` | The comment says `# W 160, D 100, H 80`, while line 70 correctly says 42.9 / H 65. | Change the comment to H 65. |
| G6D-N1 | NOTE | `docs/STATUS.md:33, 36` | The Phase 6 first-pass log says "160 × 80 × 2.5" and "External size 160 × 100 × 80 (R7.3)". This is history, but line 36 reads as a current statement. | Append "(65 since rev 5)". |
| — | info | `docs/reviews/gate6.md:189` | The R7.3 row says 80; it is the historical round-1 record and this section supersedes it. | None. |
| — | ok | `scripts/power_budget.py`, `mech/board_model.py`, `mech/render.py`, `mech/knob.py`, `fit_check.py` | No hard-coded enclosure height. | — |

N17(c) from round 2 (`meta.date`) is not part of this delta; I did not re-check it.

### 6.5 Findings summary

| # | Sev | Finding |
|---|---|---|
| G6D-M1 | MINOR | The enclosure-designer agent prompt and the project brief still say 80 mm (6.4). |
| G6D-N1 | NOTE | There are stale "80" comments in `enclosure.py:61` and in the `STATUS.md` history lines 33/36. |
| G6D-N2 | NOTE | The front-label check covers only the Z edges (not X) and the ferrule (not the Ø20 plug handle). It is adequate today; consider adding the X band and reporting the handle overlap as info. |
| G6D-N3 | NOTE | Add a README print note on elephant-foot compensation for the 0.7 mm-stem 3.6 mm debossed legends. Check "OFF" on the first print. |

Gate 6 remains **PASS** with the height and legend changes. The open items from §5.6 are unchanged: N14 must be done before Phase 7, and N9 is still a 🧑 decision. N1 is closed.
