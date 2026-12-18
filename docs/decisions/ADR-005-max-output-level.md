# ADR-005 — Max output level and volume placement

Status: **accepted — 1.0 Vrms (user, Gate 1)**. Date: 2026-12-14.

## Context
The USB port gives 500 mA. Eight channels driving 32 Ω at full scale must fit under the eFuse's *minimum* trip point (401 mA). This sets the highest usable output level.

## Options (from `scripts/power_budget.py`, worst case 32 Ω, all 8 channels, continuous 0 dBFS sine)
| Max output | Total current | Fits 500 mA rule? | Into 32 Ω | Into 300 Ω |
|---|---|---|---|---|
| **1.0 Vrms** | 372 mA | **yes** (29 mA margin) | 31 mW | 3.3 mW |
| 1.2 Vrms | 417 mA | no (16 mA over) | 45 mW | 4.8 mW |
| 1.5 Vrms | 484 mA | no | 70 mW | 7.5 mW |
| 2.0 Vrms | 597 mA | no, and clips on ±4 V rails | 125 mW | 13 mW |

## Decision (proposed)
1.0 Vrms at 0 dBFS with the volume fully up, set by a resistive attenuator between the DAC and the buffer. Volume pots sit between the buffer and each OPA1622, which runs at unity gain.
1.0 Vrms is loud for 32 Ω headphones and adequate (≈ 97–101 dB SPL peaks) for typical 300 Ω studio headphones. The aux 5 V input (ADR-007) was added at Gate 1, but the level stays 1.0 Vrms so behaviour is the same on USB-only power.
