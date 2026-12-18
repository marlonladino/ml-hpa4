# ADR-009 — PCB stackup, USB 90 Ω geometry and net classes

Status: **accepted (🧑 user, 2026-12-14)** (Phase 4, 2026-12-14). Numbers come from `scripts/impedance.py`; rerun it after any change. Last run: PASS.

## Context
- R8.3: the board has 4 layers and uses a JLCPCB standard stackup. USB D+/D− must be 90 Ω ±10 % differential, with the geometry derived from that stackup.
- The CH334F hub's upstream port can run at high speed (480 Mbit/s), so the J1 → U1 → U16 pair is a real transmission line. The four downstream pairs to the PCM2706C bridges are full speed (12 Mbit/s). They get the same geometry because it costs nothing.
- Pads the pair has to reach: USB-C signal pads are 0.3 mm wide at 0.5 mm pitch; the CH334F QFN-24 has 0.25 mm leads at 0.5 mm pitch. A narrow pair needs less neck-down at both ends.

## Stackup data (source)
Taken from **https://jlcpcb.com/impedance**, read 2026-12-14. The page carries no version or date, only "© 2026". Values were copied as listed:

| Stackup | L1–L2 prepreg | h (mm) | Dk | L2–L3 core (incl. Cu) | Dk | Outer / inner Cu |
|---|---|---|---|---|---|---|
| **JLC04161H-3313** (chosen) | 3313 ×1 | 0.0994 | 4.1 | 1.265 | 4.6 | 1 oz 0.035 / 0.5 oz 0.0152 |
| JLC04161H-7628 | 7628 ×1 | 0.2104 | 4.4 | 1.065 | 4.6 | same |
| JLC04161H-2116 | 2116 ×1 | 0.1164 | 4.16 | 1.265 | 4.6 | same |
| JLC04161H-1080 | 1080 ×1 | 0.0764 | 3.91 | 1.265 | 4.6 | same |

Solder mask, from the same page ("Controlled Impedance PCB Parameters"): Dk 3.8; 1.2 mil over the laminate, 0.6 mil over copper.
The page does **not** mark any stackup as the default or the free one. The order form's stackup choice therefore has to be set explicitly to **JLC04161H-3313**.

## Decision
1. **Stackup JLC04161H-3313**, 1.6 mm nominal (1.56 mm from the listed layers).
   - **Why 3313 rather than 7628:** the 0.0994 mm prepreg gives a 90 Ω pair of 0.145/0.15 mm. That is close to the 0.3 mm USB-C pads and the 0.25 mm QFN leads, so the neck-down stub is short. 7628 (h 0.21 mm) needs about 0.27/0.15 mm.
   - **Why also better for audio:** a thinner L1–L2 dielectric couples every L1 trace more tightly to the ground plane. That means less loop area, less crosstalk between the 8 analog channels, and less pickup of the charge pump.
2. **Layer use**

   | Layer | Use |
   |---|---|
   | L1 | Parts and all critical routing: USB pairs, I²S, crystal, analog audio, decoupling loops |
   | L2 | **Solid GND, no splits** (architecture §4). Only via antipads cut it; nothing is routed on L2 |
   | L3 | Power pours: V_SYS, +4V2, −3V9, 3V3_A, 3V3_D, V_USB/V_BR in their zones, per `docs/layout_plan.md`. All unused L3 area is filled with GND and stitched to L2 |
   | L4 | Secondary signals: slow control (RAIL_EN, AMP_EN, SSPND, LED), and short audio jumps only where L3 underneath is GND fill or a quiet analog rail |

   L4 sits 0.0994 mm from L3 and 1.265 mm from L2, so **its reference is L3**. USB and I²S must therefore never be routed on L4.
3. **USB 90 Ω differential, L1 over L2: w = 0.145 mm, s = 0.15 mm** (edge to edge).
   - Field solver, with solder mask: **Zdiff = 89.4 Ω**, εeff 3.04.
   - Sensitivity: w ±0.02 mm → 95.6 / 84.5 Ω; s +0.02 mm → 91.4 Ω; h ±10 % → 87.3 / 92.4 Ω. Every case is inside R8.3's ±10 % (81–99 Ω).
   - Keep ≥ 0.45 mm (3 × s) from other copper and the pour. Gaps for the AC/ESD parts and the 22 Ω series resistors are allowed.
   - Match the D+/D− lengths within 0.15 mm per pair. No vias on the upstream pair, and at most 2 per downstream pair, each with a GND stitching via within 1 mm.
4. **50 Ω single-ended reference: w = 0.16 mm** (field solver 49.8 Ω, εeff 3.27). Nothing on this board needs 50 Ω; the value is here for test points and future use.
5. **Order-time note:** select "impedance control" with stackup JLC04161H-3313 and state "90 Ω diff, 0.145/0.15 mm, L1 ref L2". Ask JLC to compare it with their calculator. The value **was not cross-checked with JLC's own calculator**: it is an interactive tool, and the page shows no example results (UNVERIFIED cross-check). The script's closed form and field solver agree with each other (see below).

## Method (`scripts/impedance.py`)
- **Closed form** (no mask):
  - Hammerstad & Jensen microstrip with the thickness correction.
  - Edge-coupled differential via the IPC-2141A/Wadell factor: Zdiff = 2·Z0·(1 − 0.48·e^(−0.96·s/h)).
  - IPC-2141A's simple Z0 = 87/√(εr+1.41)·ln(5.98h/(0.8w+t)) is printed for reference only, because it is not valid for w/h > 1 (it gives 45 Ω where H-J gives 50).
  - Closed-form results for 3313: 50 Ω → 0.175 mm; 90 Ω @ s 0.15 → 0.170 mm.
- **Field solver** (the design numbers):
  - 2-D quasi-static finite-difference Laplace solver, energy method, grid h/20, grounded box ≥ 10 h away.
  - Includes the conformal solder mask (Dk 3.8, thicknesses as above).
  - Odd-mode Zdiff = 2·Z_odd, with Z = 1/(c·√(C·C_air)).
- **Self-check:** the closed-form 50 Ω width without mask (0.175 mm) gives 50.6 Ω in the solver (1 % difference).
- **Effect of the mask:** it lowers the impedance by ~4–5 Ω, so the masked widths are narrower than the closed-form ones.
- **Limits of the model:**
  - Rectangular trace (no etch trapezoid; etch makes the real trace narrower at the top, which raises Z by ~1–2 Ω).
  - Prepreg resin flow ignored.
  - Dk is the listed value at the vendor's test frequency.
- JLC tolerance on controlled impedance is typically ±10 % (not re-read). The geometry is centred on 90 Ω, so the expected manufacturing spread stays inside R8.3.

## Net classes
Widths from IPC-2221 (external 1 oz, internal 0.5 oz, ΔT 10 °C) and the currents in `docs/power_budget.md`:

| Class | Nets | Design current | IPC min outer | **Width** | Clearance | Why |
|---|---|---|---|---|---|---|
| USB_90 | USB_DP/DN_J, S*_USB_DP/DN(_H) | — | — | **0.145 / gap 0.15** | 0.45 to others | 90 Ω, above |
| PWR_IN | VBUS_J1, VBUS_F, V_USB, VBUS_J2, V_AUX, V_SYS | 2.0 A (TPS2121 ILM max, fault) | 0.78 | **1.0** (pour where possible) | 0.25 | Survives the current-limit case; USB side ≤ 0.5 A |
| PWR_RAIL | V_POS, V_NEG, CP_OUT, 3V3_A, 3V3_D, 3V3_HUB, V_BR | 0.30 A (LDO limit; 168 mA worst use) | 0.06 | **0.5** (L3 pour preferred) | 0.2 | IR drop < 10 mV over 100 mm (0.5 mm × 35 µm ≈ 1 mΩ/mm); low inductance to the decoupling |
| AUDIO_OUT | OPA1622 OUT → jack T/R | 88 mA pk (16 Ω) | 0.01 | **0.5** | 0.3 | Low series R (crosstalk budget: < 10 mΩ shared, architecture §4) |
| AUDIO | DAC out, attenuator, buffer, SRC bus, toggle, pot, driver inputs | < 1 mA | — | **0.25** | 0.3 | Low R, robust; extra clearance against digital |
| DEFAULT | Logic, I²S, crystal, control | — | — | **0.2** | 0.2 | JLC min 0.09/0.09 (capabilities page, read 2026-12-14) |

- **Vias:**
  - 0.3 mm drill / 0.6 mm pad by default (JLC min 0.15/0.25).
  - Power: 2 × 0.3 mm vias per amp of PWR_IN.
  - GND stitching: 0.3/0.6 vias on a ≤ 5 mm grid along the USB pairs and around the zones.
- **Inner layers are 0.5 oz.** L3 power distribution should therefore be pours, not traces: a 0.5 mm L3 trace carries only ~0.3 A at 10 °C.

## Amendment 1 — L4 exceptions (🧑 user, 2026-12-15, Gate 4 G4-03R)
L4 stays a slow-signal layer referenced to L3, with these accepted exceptions (numbers from `docs/reviews/gate4.md` round 2 and `routing_notes.md` §4, enforced by `scripts/check_routing.py`):
- **Power on L4** at full net-class width only, with ADR via counts (2 vias per amp per end; V_SYS hop 4 + 4, V_AUX band 4 + 4, V_POS link 2 + 2). USB-side VBUS_J1/V_USB ends behind the ≤ 0.5 A eFuse may use 1 via.
- **One LRCK_SRC hop per lane** (≈ 4.2 mm as built, 2 vias) only over L3 GND copper, with a GND via ≤ 1 mm from each hop via.
- **Short line-level audio jumps** (POT/SRC/VOL ≤ 7.2 mm), including SRC2/3/4_R running ≈ 3.5 mm over an L3 copper gap at the toggles. Over the gap the reference falls back to L2 for ≈ 3.35 mm (negligible at line level; the −114 dB figure in gate4.md round 2 is for the VOL_R parallel run on L1). Return current at audio frequencies follows resistance, so the 19 jump vias without a GND via ≤ 1 mm (worst 4.2 mm) are accepted.
- Never on L4: USB D+/D−, crystals, I²S other than the LRCK hop.

## Consequences
- The fab order must name JLC04161H-3313 and impedance control. This may add cost; re-check at Phase 5.
- `scripts/impedance.py` is the check for this ADR. It exits non-zero if the geometry is outside ±5 % of target or below JLC minimums.
- The layout DRC rules (net classes) are set from the table above when the PCB file is created.
