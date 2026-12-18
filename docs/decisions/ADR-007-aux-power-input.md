# ADR-007 — Aux 5 V power input

Status: **accepted** (user chose "Aux 5 V power input" at Gate 1, 2026-12-14). Connector choice below is proposed; it can change in Phase 2.

## Context
USB-only power caps the analog side at 401 mA (eFuse minimum trip). An aux 5 V input lets the analog stages run from a wall adapter. This removes the USB budget limit for heavy loads (16 Ω, several headphones) and suits hosts that supply little power (tablets/phones).

## Options
| Option | Parts | Notes | Verdict |
|---|---|---|---|
| **Priority power mux TPS2121RUXR** | C485916, 40,868 in stock, $0.92 | DS: 2.8–22 V, 56 mΩ, priority supervisor (PR1) picks IN1 when present, 5 µs seamless switchover (CP2/XREF), adjustable OV cut-off per input, shared current limit ILM (RILM 18–100 kΩ; 80 kΩ → 1.0/1.5/2.0 A) | **Chosen** |
| Two ideal diodes LM66100 (C2869734) | cheap | "Highest voltage wins" — with two nominal-5 V sources the choice is random, so USB could still be loaded | Rejected |
| TPS2115A (C140321) | 802 stock | 2.8–5.5 V only (no headroom for an over-voltage adapter), no OV | Rejected |

## Decision
- **Aux connector: a second USB-C receptacle, power-only** (VBUS, GND, CC1/CC2 with 5.1 kΩ), labelled "5V DC" on the rear. Any USB-C charger works. The manual asks for one rated **≥ 2 A at 5 V**, because TPS2121's maximum current limit is 2 A. (A 5.5/2.1 mm barrel jack is the alternative if preferred.)
- Aux → ferrite + TVS → **TPS2121 IN1 (priority)**, OV1 set ≈ 5.6 V nominal (43k/10k). **Gate 2 correction (G2-13):** with VREF and resistor tolerances the trip window is 5.27–5.93 V, so it does *not* guarantee the LM27761 5.8 V abs max, and it can reject a compliant source above 5.27 V (which then falls back to USB power). Accepted residual risk: use a regulated 5 V adapter; a dedicated OVP clamp would be needed for full protection.
- USB VBUS → ferrite + TVS → **TPS2553 (≤ 500 mA)** → node VBUS_PROT → (a) PCM2706C VBUS pin and (b) **TPS2121 IN2**. The bridge sits *behind* the TPS2553, so total USB current can never exceed 500 mA in any mode.
- TPS2121 OUT = V_SYS → the analog/DAC regulators (architecture §5).
- The bridge is always powered from USB, so with no host connected SSPND stays low (pull-down) and the amp rails stay off even with aux present.

## Consequences
- Rear panel: two USB-C (data+power, power-only) → enclosure labels "USB" / "5V DC".
- In aux mode, worst-case 32 Ω load is 326 mA against a 1.0 A minimum limit. 16 Ω on all 8 channels at full scale is now limited by the LM27761 (259 mA needed vs 250 mA rated, 300 mA abs max) — recorded as risk K2b.
- Pulling the aux plug while playing loud switches back to USB (5 µs). If the load is then above 401 mA, the TPS2553 limits current and the sequencer mutes on V_SYS undervoltage. This is a bench test.
