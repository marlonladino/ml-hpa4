# ML-HPA4: project status

**Rev B, 2026-12-18. The design is complete, but no unit has been built or measured yet.** Every performance figure in this
repository is a requirement, a datasheet value or a calculation until the bring-up plan has been run on real hardware.

| Phase | State |
|---|---|
| Requirements, architecture, parts, schematic | Done, reviewed (`reviews/gate2_revB.md`, `reviews/gate3_revB.md`) |
| PCB layout | Done: KiCad DRC 0 violations, 0 unconnected, 0 parity issues (`reviews/gate4.md`) |
| Fabrication outputs | Done (`../out/README.md`, `../out/fab/ORDER_NOTES.md`) |
| Enclosure | Done: fit check with 0 FAIL (`reviews/gate6.md`, `../mech/fit_check.md`) |
| Final audit | Done (`reviews/final.md`) |
| Prototype and bench tests | **Not started.** Follow `bringup_test_plan.md` |

## Known limits
- Audio is USB Audio Class 1: 16-bit, up to 48 kHz (ADR-001).
- The PCM2706C supply can be 4.326 V at a worst-case 4.40 V USB port, against its 4.35 V minimum. Accepted deviation, test B15.
- The upstream USB breakout (about 9.5 mm) is not fully coupled (requirement R8.3). Accepted deviation.
- Stock of the PCM2706C and the Alps pots was low on 2026-12-15. Check it before ordering.

## History
- The reviews in `reviews/` are kept as written. They use the earlier name HPA-4 and mention internal files that are not part
  of this repository.
- 2026-12-18: renamed ML-HPA4 and published with the open source hardware logo. Copper, mask, paste, drills, BOM and placement
  are the ones that passed the final audit; only the bottom silkscreen changed.
