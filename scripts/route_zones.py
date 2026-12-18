"""ML-HPA4 copper zones (pure data, Python 3.9; used by route_plan.py and route_pcb.py). Board frame (X right, Y rear).

ADR-009 layer use:
  L1 F.Cu  : parts + critical routing, GND pour (lowest priority)
  L2 In1.Cu: solid GND over the whole board, no splits
  L3 In2.Cu: power pours below, GND fill everywhere else (stitched to L2)
  L4 B.Cu  : slow signals, GND pour

L3 plan (docs/reviews/routing_notes.md section 2). The power regions are horizontal bands under the parts they feed,
in the order of the lanes' cross-section (front -> rear). Planarity on L3: every band reaches its source without
crossing another band. V_POS (fed from U4, below the 3V3_A/3V3_D bands) cannot: its two bands are tied by one
0.5 mm link at the right end (route_plan.stage_ctrl), fed by the leftover router at class width.
"""

W, D = 150.0, 94.0


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# name -> (net, list of polygons). Polygons on In2.Cu, priority above the In2 GND fill.
L3_POWER = {
    # V_POS (+4.2 V): band C under the OPA1612 V+ pins (Y 29.9-30.2) and band E under the OPA1622 V+ pins/caps
    # (Y 16.4-19.1); tied by one 0.5 mm link near X 134 (route_plan.stage_ctrl), fed from U4 by the leftover router.
    "V_POS_C": ("V_POS", [rect(1.0, 27.6, 137.2, 32.2)]),
    "V_POS_E": ("V_POS", [rect(1.0, 12.4, 144.6, 18.0)]),
    # V_NEG (-3.9 V): band D under the OPA1622 EP / V- caps (Y 19.6-22.3) and OPA1612 V- (Y 25.3-26.1).
    # Gate 4 (G4-11): the 1.4 mm strip down the right edge (necked to 0.3 mm by the edge-fence vias) is gone; U5
    # feeds the band by a PWR_RAIL trace (leftover router)
    "V_NEG_D": ("V_NEG", [rect(1.0, 18.5, 144.6, 27.0)]),
    # 3V3_A: band B under the DAC AVDD/CPVDD pins (Y 41.2-42.9) + extension to U7 (Y 46.1)
    "3V3_A_B": ("3V3_A", [[(1.0, 37.6), (134.0, 37.6), (134.0, 43.4), (146.6, 43.4), (146.6, 47.0), (1.0, 47.0)]]),
    # 3V3_D: band A under the DAC DVDD pins (Y 48.7-50.2), the 74LVC125A row (Y 58.9-60.6), U19/U20,
    # + extension to U6 (Y 58.5)
    # Gate 4 (G4-03): a notch per lane at the top edge (X xj-1.3 .. xj+2.3, Y 56.0-61.8) leaves L3 GND fill
    # under the LRCK_SRC L4 hop (bridge pin 5 -> 74LVC125A pin 2), so its return stays on GND
    "3V3_D_A": ("3V3_D", [[(1.0, 47.6), (134.0, 47.6), (134.0, 55.6), (146.6, 55.6), (146.6, 60.6), (134.0, 60.6),
                           (134.0, 61.8)] + [q for xj in (124.5, 87.0, 49.5, 12.0) for q in
                                             ((xj + 2.3, 61.8), (xj + 2.3, 56.0), (xj - 1.3, 56.0), (xj - 1.3, 61.8))]
                          + [(1.0, 61.8)]]),
    # USB domain (rear): V_BR band F under the bridge VDD pins (Y 69.8-70.8), 3V3_HUB island at the hub,
    # V_USB island at the eFuse / LDO cluster.
    # Gate 4: a V_BR tab up to U18 pin 6 (the switch output; its via lands in the tab), cut out of 3V3_HUB's
    # lower-left corner
    # (one polygon: two overlapping zones of one net at the same priority are a DRC zones_intersect error)
    # Gate 4 round 2 (G4-11): band grown 1.0 mm to the front (Y 67.6) so the via antipads round the bridge VDD
    # pins and the hub's U18 cluster leave >= 2 mm of copper across it everywhere (check_routing l3_section)
    "V_BR_F": ("V_BR", [[(9.0, 67.6), (134.0, 67.6), (134.0, 72.2), (66.2, 72.2), (66.2, 74.9), (63.9, 74.9),
                         (63.9, 72.2), (9.0, 72.2)]]),
    "3V3_HUB": ("3V3_HUB", [[(66.5, 73.7), (73.4, 73.7), (73.4, 81.6), (64.2, 81.6), (64.2, 75.2), (66.5, 75.2)]]),
    # V_AUX band under the power mux (Gate 4 G4-03: no V_AUX power trace on L4): FB2 pad 2 (aux input after
    # the ferrite) -> TPS2121 IN1 / C3 / C46, and the tops of the OV/PR dividers R24 / R22 and TP8. Ends 1.4 mm
    # from the right board edge so the edge-fence GND vias (0.9 mm in) keep L3 GND fill round them
    "V_AUX_M": ("V_AUX", [[(139.4, 69.4), (148.6, 69.4), (148.6, 79.2), (140.6, 79.2), (140.6, 84.8),
                           (138.2, 84.8), (138.2, 79.2), (139.4, 79.2)]]),
    "V_USB_G": ("V_USB", [[(56.0, 72.6), (63.8, 72.6), (63.8, 82.2), (68.0, 82.2), (68.0, 88.8), (56.0, 88.8)]]),
}

# zone clearance (pour to other nets) and thermal relief
ZONE_CLR = 0.3
THERMAL_GAP = 0.3
THERMAL_SPOKE = 0.4
MIN_ISLAND_MM2 = 4.0     # copper islands below this area are removed by the filler

# whole-board outline for the GND planes/pours (the filler clips to the board edge with the 0.3 edge clearance)
FULL = rect(-1.0, -1.0, W + 1.0, D + 1.0)


def zones():
    """All copper zones: (net, layer, polygon, priority, name). Higher priority fills first."""
    z = [
        # L2: solid GND, the reference plane of every L1 signal.
        # Gate 4 (G4-12): THT GND pads (jack sleeves, pot B pins, toggle tabs) get thermal spokes on every layer
        # for hand soldering (SMD pads and vias stay solid)
        {"net": "GND", "layer": "In1", "poly": FULL, "prio": 0, "name": "L2_GND", "thermal": True, "clearance": 0.2},
        # L3: GND fill under everything that is not a power band
        {"net": "GND", "layer": "In2", "poly": FULL, "prio": 0, "name": "L3_GND", "thermal": True, "clearance": 0.3},
        # L1 / L4 GND pours (stitched to L2 by vias); thermal reliefs on the outer layers for hand soldering
        {"net": "GND", "layer": "F", "poly": FULL, "prio": 0, "name": "L1_GND", "thermal": True, "clearance": 0.3},
        {"net": "GND", "layer": "B", "poly": FULL, "prio": 0, "name": "L4_GND", "thermal": True, "clearance": 0.3},
    ]
    for name, (netname, polys) in L3_POWER.items():
        for i, p in enumerate(polys):
            z.append({"net": netname, "layer": "In2", "poly": p, "prio": 5, "name": f"L3_{name}_{i}",
                      "thermal": False, "clearance": 0.3})
    return z
