# N15: panel nut and washer for the RK09712200HA pots

Author: parts-sourcing agent. Verified 2026-12-15. Scope: Gate 6 note N15 (`docs/reviews/gate6.md`).
This review changes no other file.

## 1. The bushing (what the nut must fit)

Source: **[DS-ALPS]** Alps Alpine RK097 catalog (Update 2510), p.2, Drawing No.2 (RK09712200HA). Fetched and rendered 2026-12-15:
https://tech.alpsalpine.com/cms.media/product_catalog_rv_01_rk097_en_d953249ce7.pdf

- Thread: **M7 × 0.75**.
- Bushing length from the mounting surface: **LB = 7**.
- Shaft: L1 = 20, Ø6, 4.5 across the flat, flat length ℓ = 12.
- The catalog does not mention a nut, a washer or any attached parts for the RK097. No RK097 accessory number is given.
- The drawing does not dimension the threaded length separately. This review assumes the thread runs the full 7 mm, which is how the drawing shows it.

## 2. Candidates found

| # | Part | Source / link | Status | Nut A/F × T | Washer |
|---|------|---------------|--------|-------------|--------|
| A | **Alps Alpine RKZ00023TA**, "Nut & Washer for Potentiometer", M7, hex nut + flat washer, RS stock no. 220-1684 (pack of 100) / 220-1685 | https://uk.rs-online.com/web/p/potentiometer-accessories/2201684 | **UNVERIFIED**. RS, rsdelivers and manuals.plus returned HTTP 403 to the fetch tool on 2026-12-15. Part number, size "M7" and "hex nut and flat washer" come only from search-engine snippets of the RS pages. No Alps page or drawing for RKZ00023TA was readable. | not verified | not verified |
| B | **Alps standard M7×0.75 attached hardware** (drawing, not a buyable part number) | Alps catalog page "16mm Size Metal Shaft Type / Attached Parts" (p.328), RK163 series, served by LCSC as the datasheet of C370978: https://datasheet.lcsc.com/datasheet/pdf/79689b943819e7ca54e22f395f2ce37a.pdf?productCode=C370978 (fetched and rendered 2026-12-15) | **VERIFIED drawing**. This is Alps' own M7×0.75 nut and washer, but the drawing belongs to the RK163, which ships with them. It is not an orderable accessory. | **A/F 11 × 2**, M7×0.75 | **Ø12 / Ø7.2 × 0.5** |
| C | **Synth-Parts MM7x075Bl**, "Nut M7 x 0.75 mm", iron, metallic bright (item 5891), €0.46, stock 100+ | https://www.synth-parts.com/en/products/accessories/nut/5891/nut-m7-x-0.75-mm | **VERIFIED** on 2026-12-15. The page states fine thread M7 × 0.75, "thickness is 2 mm and wrench size is 10 mm". Black variant: item 5888, same dimensions. | **A/F 10 × 2** | none |
| C' | **Synth-Parts MM7x075**, "Nut and Washer M7 x 0.75 mm, SW10" (item 5893), €0.84, stock 100+ | https://www.synth-parts.com/en/products/accessories/nut/5893/nut-and-washer-m7-x-0.75-mm-sw10 | Nut **VERIFIED** (SW10, 2 mm). Washer dimensions are **not stated** on the page. | A/F 10 × 2 | not stated |
| D | PSP MUTTER-M7-ALPHA, Rapid 19-6234, £0.233 at 20+, 294 in stock | https://www.rapidonline.com/psp-mutter-m7-alpha-nut-metal-1-pc-potentiometers-accessories-19-6234 | Fetched 2026-12-15. The page gives "(Ø x H) 10 mm x 2.00 mm", "Receptacle M7". It does not say whether "Ø 10" is the A/F, and it gives no thread pitch except a mislabelled "Inside Diameter 0.75 mm". **A/F not verified.** | 10 (?) × 2.0 | none |
| E | OKW A6207009 round nut M7 × 0.75, Rapid 51-9411, £1.49 at 5+, 260 in stock | https://www.rapidonline.com/okw-a-62-07-009-round-nut-for-potentiometer-m7x0-75-13-5mm-51-9411 (OKW page https://www.okw.co.uk/en/Acc.-Combination-Knobs/A6207009.htm confirms "Round nut M7 x 0.75", "for fixing the potentiometers at front panels") | VERIFIED: Ø13.5 × 2.5, round, so it needs OKW's pin spanner. | round Ø13.5 × 2.5 | none |
| — | LCSC | jlcsearch `q=M7 nut` returned `{"components":[]}`. Web searches for an LCSC M7×0.75 nut found no C-number. | **No LCSC part found.** | — | — |
| — | Mouser / Digi-Key | The Digi-Key keyword search for "potentiometer nut M7 x 0.75" returned no results. Mouser timed out twice, including the Alpha TW-700219 nut drawing. | Not verified | — | — |

Sources I could not read (HTTP 403 or timeout), so nothing from them is relied on: RS (all regions), rsdelivers, Bürklin 043907075N, TME, manuals.plus, amplifiedparts, Mouser.

## 3. Recommendation

1. **Nut: Synth-Parts MM7x075Bl (item 5891)**, or 5888 in black. It is the only buyable part whose thread, A/F and thickness I verified on a page I actually fetched: **M7×0.75, A/F 10, 2 mm**. Qty 4 + 2 spare. Alternative: if RS can be opened by hand, check the drawing of **Alps RKZ00023TA** and prefer it. Expect it to match Alps' own M7 hardware (A/F 11 × 2, washer Ø12/7.2 × 0.5), but that is unconfirmed.
2. **Washer (optional, recommended for the PETG plate): no verified buyable part.** Alps' own M7 washer is Ø12 / Ø7.2 × 0.5 (candidate B). The Synth-Parts nut-and-washer set C' supplies a washer of unstated size. ISO 7089 has no M7 size. Options:
   - buy C' and measure the washer;
   - use any 7.2–7.4 ID × ≤ 12.5 OD × ≤ 0.8 washer;
   - leave the washer out.

   A sample check is required in every case. The washer's job is to spread the nut load on the PETG and cover the Ø7.8 hole. The A/F 10 nut alone already covers that hole (inscribed Ø10 vs Ø7.8: 1.1 mm overlap per side).
3. LCSC has no candidate, so this line cannot go on the JLC order. It is a separate purchase and is **not** added to `parts/bom_master.csv` by this review.

## 4. Stack-up and thread engagement [CALC]

Positions are in the board frame (`mech/interface.yaml`, rev 5). Front panel: inner face Y = −0.5, outer face Y = −3.0 (2.5 thick). The pot mounting face sits on the panel inner face (Y −0.5), so the bushing end is at −0.5 − 7.0 = **−7.5**. Knob rear face: `mech/knob.py` REAR_FACE_Y = −0.5 − 7.0 − 1.5 = **−9.0**.

| | with washer 0.5 + nut 2.0 (board_model ASSUME, = candidate C + Alps washer) | nut only, no washer | Alps hardware A/F 11 × 2 + 0.5 washer (B) | OKW round nut 2.5 + washer 0.5 (E) |
|---|---|---|---|---|
| Thread beyond panel outer face | 7.0 − 2.5 = **4.5** | 4.5 | 4.5 | 4.5 |
| Stack on the panel | 2.5 (Y −3.0 → −5.5) | 2.0 (→ −5.0) | 2.5 (→ −5.5) | 3.0 (→ −6.0) |
| **Thread engagement** | **2.0 mm = 2.67 pitches (full nut height)** | 2.0 = 2.67 P | 2.0 = 2.67 P | 2.5 = 3.33 P |
| Thread left past the nut | 2.0 | 2.5 | 2.0 | 1.5 |
| Axial gap nut → knob rear face (−9.0) | **3.5** | 4.0 | 3.5 | 3.0 |
| Nut across corners vs knob Ø15 | 11.55 | 11.55 | 12.70 | 13.5 |

- **Worst case.** Allow PETG plate +0.2 (2.7) and a 0.3 gap between the pot face and the panel inner face before tightening. The thread beyond the panel is then 7.0 − 2.7 − 0.3 = 4.0. That is still ≥ 2.5 (washer + nut), so the nut stays **fully engaged with ≥ 1.5 mm to spare**. Losing the first thread to the end chamfer costs < 1 pitch and does not change this.
- A nut of 2 mm is 2.67 pitches. That is the normal engagement for a thin potentiometer panel nut (the same as Alps' own 2 mm nut). The load is only the panel clamp plus knob push. A light torque is enough: the plate is PETG, and the pot is soldered, so overtightening pulls on the pins if the face is not flush.
- The knob (Ø15) is larger than every nut's across-corners dimension. Its only relationship to the nut is axial, and it keeps ≥ 3.0 mm in every case (fit_check requires ≥ 1.0).
- fit_check's panel-neighbour check uses `max(POT_NUT_AF/√3, 7.5)`. For both A/F 10 and A/F 11 the knob radius of 7.5 dominates, so the neighbour results do not change.

## 5. Do the ASSUME values in `mech/board_model.py` have to change?

**No change is required.**
- `POT_NUT_AF = 10.0` and `POT_NUT_T = 2.0` match the verified Synth-Parts MM7x075Bl nut exactly.
- `POT_WASHER_D, POT_WASHER_T = 12.0, 0.5` match Alps' documented M7 washer exactly (Ø12 × 0.5, ID Ø7.2).

Suggested follow-up for the owner of board_model / interface.yaml, not done here:
- Change the source tags from [ASSUME] to:
  - nut: "Synth-Parts MM7x075Bl, verified 2026-12-15";
  - washer: "Alps attached-parts drawing (RK163 catalog p.328) geometry; buyable washer still to be confirmed on a sample".
- If the Alps RKZ00023TA is bought instead and its drawing shows A/F 11, set `POT_NUT_AF = 11.0`. Section 4 shows that every clearance still passes.
- The Gate 6 hint of a vendor-model nut of A/F 12 × 3 also passes: axial gap 2.5, corners 13.9 < 15.

## 6. N15 status

Closable on the sourcing side. A buyable M7×0.75 nut with verified A/F 10 × 2 exists (Synth-Parts MM7x075Bl), and its thread engagement is full (2.67 pitches) with ≥ 1.5 mm of spare thread worst case. Still open:
- the washer, for which no orderable part has verified dimensions;
- the Alps accessory RKZ00023TA, whose dimensions are UNVERIFIED because the RS page could not be read.
