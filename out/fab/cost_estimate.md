# Cost estimate (scripts/cost_estimate.py)

SMT joints per board (JLC parts): 1018; JLC BOM lines: 24 Basic + 23 Extended.

| item | 5 units | 20 units | source |
|---|---|---|---|
| bare main PCB (4 L, 150 x 94, JLC04161H-3313, ENIG) | 55.00 | 120.00 | ASSUMPTION: replace with the JLC cart quote |
| PCBA fees, Economic (setup, stencil, joints, 23 extended feeders, placement confirm) | 88.91 | 113.35 | JLC fee page |
| PCBA fees, Standard (alternative) | 129.20 | 153.64 | JLC fee page |
| JLC-assembled parts (JLC price ladder at the order quantity, +3 % attrition) | 328.99 | 1176.28 | parts/stock_check.json (live) |
| hand-assembly parts at LCSC (jacks, toggles, pots, + spares) | 127.44 | 458.32 | parts/stock_check.json (live) |
| pot spacer bare board (30 / 100 pcs) | 6.00 | 10.00 | ASSUMPTION |
| shipping | 25.00 | 35.00 | ASSUMPTION |
| **total, Economic PCBA** | **631.34** | **1912.95** | |
| per unit, Economic | 126.27 | 95.65 | |
| total, Standard PCBA | 671.63 | 1953.24 | |

Not included: enclosure print, knobs, screws/inserts, customs/VAT, JLC coupons. Largest part costs (5 units):

- C2651268 PCM2706CPJTR: 20 x 8.18 = 171.78
- C368502 NMJ6HCD2: 21 x 2.8525 = 59.90
- C2876559 OPA1622IDRCR: 20 x 2.5256 = 53.04
- C470545 RK09712200HA: 21 x 2.1111 = 44.33
- C107671 PCM5102APWR: 20 x 1.4805 = 31.09
- C545196 2MD3T2B1M6RES: 16 x 1.4504 = 23.21
- C94590 OPA1612AIDR: 20 x 1.0549 = 22.15
- C477447 TPS3808G01DRVR: 10 x 0.8104 = 8.10
