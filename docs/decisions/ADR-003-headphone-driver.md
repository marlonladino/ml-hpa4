# ADR-003 — Headphone driver and buffer

Status: proposed. Date: 2026-12-14.

## Driver options
| Part | LCSC | Stock | Iq (8 ch total) | Facts | Verdict |
|---|---|---|---|---|---|
| **TI OPA1622IDRCR** (VSON-10) | C2876559 | 2726, $3.22 | 8 × 2.6 mA (3.3 max) | DS: −119 dB THD+N at 142 mW/32 Ω, ±2…±18 V supply, unity-gain stable, > 600 pF load, short-circuit protected, **EN pin with reduced-pop shutdown** (5 µA off), GND pin referenced EN; app example ±5 V / 150 mW into 32 Ω | **Chosen** |
| TI TPA6120A2DWPR | C70439 | 1799, $2.88 | 8 × 13 mA | Current-feedback, min ±5 V supply (LCSC param), ~104 mA idle per rail would eat the USB budget | Rejected (power) |
| NJRC NJM4556AM | C3018893 | 3363, $0.26 | ~8 mA/pkg | 70 mA out, cheap; lower linearity and no enable/mute pin | Rejected (no EN, specs) — cheapest fallback |
| TI OPA1688IDR | C206212 | 1909, $0.99 | 1.6 mA/ch | Low Iq, rail-to-rail; output-current/THD into 32 Ω not checked in detail, no EN | Backup if OPA1622 stock drops |
| TPA6132A2 | — | 0 hits | — | — | Not available |

## Buffer/splitter options
| Part | LCSC | Stock | Facts | Verdict |
|---|---|---|---|---|
| **TI OPA1612AIDR** (SOIC-8) | C94590 | 10361, $1.34 | DS: ±2.25 V min supply, rail-to-rail output within 600 mV into 2 kΩ, 1.1 nV/√Hz | **Chosen**: drives 4 pots (2.5 kΩ) from ±4 V rails |
| NE5532DR (Basic) | C7426 | 170301, $0.11 | Basic part (no extra fee) but specified from ±5 V; ±4 V rails are below its recommended range | Rejected |
| OPA1678IDR | C192421 | 1715, $0.74 | Lower Iq, cheaper | Backup |

## Decision
1 × OPA1612 (L and R buffers) + 4 × OPA1622 (one per stereo output), all on +4.2 / −3.9 V. OPA1622 thermal pad to V− (DS §10). EN of all four OPA1622 tied to AMP_EN.
