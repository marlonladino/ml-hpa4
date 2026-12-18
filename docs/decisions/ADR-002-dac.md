# ADR-002 — DAC

Status: proposed. Date: 2026-12-14.

## Options (stock from jlcsearch/LCSC, 2026-12-14)
| Part | LCSC | Stock | Key facts | Verdict |
|---|---|---|---|---|
| **TI PCM5102APWR** | C107671 | 3575, $1.46 | DS: 112 dB SNR/DR, THD+N −93 dB @−1 dBFS, **2.1 Vrms ground-centred** output (no coupling caps, built-in charge pump), hardware-pin configured (FMT/FLT/DEMP/XSMT): **no I²C/firmware**, PLL can run from BCK, takes SCK if present, PowerSense mute | **Chosen** |
| ESS ES9018K2M | C2688377 | 582, $3.55 | Better specs but **needs I²C register setup** → a microcontroller + firmware; current-mode outputs need an I/V stage | Rejected (firmware, complexity) |
| Cirrus CS4344-CZZR | C8952 | 5311, $1.52 | Simple I²S, but output is DC-biased (needs coupling caps), lower SNR (~105 dB class), **requires MCLK** | Rejected (worse performance, more parts) |
| TI PCM5122 / ES9038Q2M / CS4398 | — | 0 hits | — | Not available |

## Decision
PCM5102A, I²S format (FMT=low), normal-latency filter (FLT=low), de-emphasis off (DEMP=low), XSMT driven by the sequencer. Separate 3.3 V LDOs for AVDD/CPVDD (analog) and DVDD (digital).
