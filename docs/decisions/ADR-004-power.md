# ADR-004 — Power input, protection and rails

Status: proposed. Date: 2026-12-14. Numbers: `scripts/power_budget.py` → `docs/power_budget.md`.

## Input protection / current limit
| Part | LCSC | Stock | Facts | Verdict |
|---|---|---|---|---|
| **TI TPS2553DBVR** | C55266 | 15995, $0.54 | DS: adjustable limit 75 mA–1.7 A via RILIM with min/nom/max equations, 85 mΩ, soft-start, reverse-voltage block, FAULT flag, 2 µs short response | **Chosen**, RILIM 59 kΩ → 401–497 mA |
| SY6280AAC | C55136 | 110326, $0.09 | Cheap adjustable switch; datasheet not yet reviewed | Backup (check datasheet in Phase 2) |
| TPS2051B | C24593 | 48536 | Fixed 500 mA *nominal* limit, so its tolerance can exceed 500 mA | Rejected |
| ESD: USBLC6-2SC6 (STMicroelectronics) | C7519 | 45719, $0.16 (2026-12-14) | D+/D− + VBUS clamp | Chosen in Phase 2: the original ST part replaces the TECH PUBLIC clone C2827654 |

## Negative rail
| Part | LCSC | Stock | Facts | Verdict |
|---|---|---|---|---|
| **TI LM27761DSGR** | C129351 | 40352, $1.32 | DS: regulated inverter, VIN 2.7–5.5 V, VOUT −1.5…−5 V adjustable, 250 mA, 2 MHz, integrated LDO 20 µVrms, EN pin | **Chosen**, set to −3.9 V (R1 220k / R2 100k, Basic parts; Phase 2) |
| LM2776DBVR | C69527 | 55634, $0.75 | Unregulated inverter 200 mA → needs a separate negative LDO | Rejected (more parts, less margin) |
| TPS65131 boost-inverter | C87663 | 1737 | ±15 V class, inductor switcher; higher rails waste USB power at 32 Ω and add noise | Rejected |

## Positive rail and 3.3 V rails
| Part | LCSC | Stock | Use |
|---|---|---|---|
| **TPS7A2042PDBVR** (4.2 V fixed) | C2877861 | 2585, $0.24 | +4V2_A, 300 mA, 145 mV dropout (DBV), 7–10 µVrms, EN pin (SSPND) |
| TPS7A2045PDBVR (4.5 V) | C2873627 | 7789 | Rejected: 4.5 V + 145 mV needs > 4.65 V in; USB can be 4.40 V |
| **TPS7A2033PDBVR** (3.3 V) | C2862740 | 111951, $0.21 | 3V3_D (DAC DVDD, logic) |
| **LP5907MFX-3.3** / TPS7A2033 | C80670 / C2862740 | 40301 / 111951 | 3V3_A (DAC AVDD + CPVDD) — final pick in Phase 2 |

## Decision
VBUS → ferrite + TVS → TPS2553 (≤ 500 mA guaranteed) → V_SYS. +4.2 V LDO, −3.9 V regulated charge pump and the 3V3_A LDO are enabled by the bridge's SSPND, so current stays < 100 mA until the first bus activity and < 2.5 mA in suspend (SSPND flags suspend, not configuration — R5.3 deviation accepted at Gate 2). Gate 2 changes: RILIM 59.0k 0.1 % (max trip ≤ 500 mA incl. tolerance), TVS SMAJ6.0A (6.0 V standoff, low leakage at 5.25 V), supervisor senses V_USB. Separate analog and digital 3.3 V LDOs.
