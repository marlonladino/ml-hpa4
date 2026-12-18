# ADR-001 — USB → I²S bridge

Status: **accepted — PCM2706C (UAC1 16-bit/48 kHz), user-approved fallback at Gate 1**. Date: 2026-12-14.

## Context
Requirement R1.2/R1.3: driverless USB Audio Class, no custom firmware, target UAC2 ≥ 24/96 (UAC1 16/48 only with approval).
A fixed-function bridge turns USB into I²S for the PCM5102A without code. Stock was checked on 2026-12-14 on JLCPCB's parts library (assembly stock) and LCSC.

## Options checked
| Candidate | Class | JLCPCB/LCSC stock (2026-12-14) | Notes |
|---|---|---|---|
| Savitech SA9123 / SA9123L (C2832042, C9900003996, C9900150444) | UAC2 fixed-function | **0** | Not available |
| Savitech SA9227, C-Media CM6632A (C5444538), CM6642 (C2798150), Comtrue CT7601 (C2831988 …), SSS1700 (C2894892 …), KTMicro KT0234S/KT0231H/KT02xx, Conexant CX31993 | UAC2 bridges / codecs | **0** | Not available |
| **TI PCM2706CPJTR** (C2651268, TQFP-32) | **UAC1**, 16-bit, 32/44.1/48 kHz, fixed-function, I²S output mode (FSEL=0), SCK out, SSPND flag | **195**, $9.04 | Driverless on all OSes. Needs a 12 MHz crystal only. Bus-powered from VBUS. Extended part |
| XMOS XU316-1024-QF60B-C24 (C6617472) / TQ128 (C6362698) | UAC2 up to 384 kHz | 87 / 120, $18–22 | **Needs firmware.** XMOS's USB Audio reference software has to be built with XMOS XTC tools for this board's pin-out and flashed to an external QSPI flash (XTAG programmer, or pre-programming the flash with a generic SPI programmer). Also needs a 0.9 V core rail, 24 MHz crystal, more power (budget does not fit at 1.0 Vrms) and a harder layout (QFN-60, 0.4 mm pitch) |
| TI PCM2704C (C2859784) | UAC1 16/48 | 296 (LCSC "USB DAC" search) | Integrated DAC + S/PDIF, **no I²S output** → would replace the PCM5102A with a worse DAC. Rejected |
| Consign/hand-solder a SA9123L from another supplier | UAC2 | n/a | Breaks the "all parts from LCSC, assembled by JLCPCB" rule. Rejected unless the user waives it |

## Recommendation
**PCM2706C (UAC1, 16-bit/48 kHz)** for rev A: zero firmware, driverless everywhere, low power (fits the budget), simple to lay out, in stock for 5–20 units.
This needs the user's approval of the UAC1 fallback (R2.1). The I²S boundary is kept clean (bridge in its own corner, test points on I²S) so a UAC2 bridge can be dropped into a later revision when one is back in stock.

If 24/96 is a must: choose XU316 and accept that XMOS reference firmware gets built and flashed (one-time, documented procedure). The max output then drops to ≈ 0.7 Vrms (or an aux supply is added), because of its extra current.
