#!/usr/bin/env python3
"""Checks on the ACTUAL fabrication files in out/fab/gerbers (Gate 4 note N18), plus Gerber renders to look at.

  .venv/bin/python scripts/check_fab.py      (after scripts/export_fab.sh has written out/fab/gerbers and work/board.json)
    -> out/fab/fab_check.md / .json, out/fab/gerber_png/*.png ; exit 1 on FAIL

FAIL rules
  ep_tent_bottom   an EP thermal via (the 27 vias the board marks front-untented / back-tented) whose copper
                   (r = 0.3) touches any B.Mask opening in the .gbs file
  via_untented     any other via whose copper touches an F.Mask or B.Mask opening, unless the opening is that of
                   a pad of the via's own net whose copper the via touches (GND vias joined to GND THT pads:
                   jack sleeve, pot GND, toggle frame, USB-C shell; listed in the report)
  ep_paste         an EP without windowpane paste (no F.Paste aperture inside the pad, or one that covers > 80 % of
                   it, i.e. the full-pad stencil of the library footprint came back), a paste aperture
                   closer than 0.075 mm to an EP via drill (route_pcb.py PASTE_KEEP), or a paste aperture that
                   covers a via drill
  drill            Excellon PTH/NPTH holes != board holes (position 0.005 mm, diameter 0.001 mm, plated/non-plated,
                   slots), or a hit in the drill file that the board does not have
  edge             Edge.Cuts extent != 150 x 94 mm (interface.yaml board.outline)
Gerber frame = KiCad frame with Y negated (absolute origin, as the drill file).
"""
import glob
import json
import math
import pathlib
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import gerber_lib as G  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
FAB = ROOT / "out/fab"
GER = FAB / "gerbers"
PNG = FAB / "gerber_png"
VIA_R = 0.3
PASTE_KEEP = 0.075
EP_REFS = ("U16", "U5", "U15", "U20", "U501", "U601", "U701", "U801")


def layer(ext):
    f = glob.glob(str(GER / f"*.{ext}"))
    if len(f) != 1:
        raise SystemExit(f"expected one *.{ext} in {GER}, got {f}")
    return G.read_gerber(f[0]), pathlib.Path(f[0]).name


def pad_poly(fp, p):
    """Board-frame (KiCad, y down) rectangle of a pad, from the footprint-frame pad centre and size."""
    a = fp["rot"]
    w, h = p["w"] / 2, p["h"] / 2
    pts = [(p["x"] - w, p["y"] - h), (p["x"] + w, p["y"] - h), (p["x"] + w, p["y"] + h), (p["x"] - w, p["y"] + h)]
    out = []
    for x, y in pts:
        if fp["side"] == "bottom":   # board.json pad positions are in the unflipped footprint frame
            x = -x
        r = math.radians(a)
        bx = x * math.cos(r) + y * math.sin(r)
        by = -x * math.sin(r) + y * math.cos(r)
        out.append((fp["x"] + bx, fp["y"] + by))
    return out


def near(objs, pt, r):
    return [o for o in objs if o.dark and o.dist(pt) < r]


def main():
    board = json.loads((FAB / "work/board.json").read_text())
    fails, rep = [], {}
    L = {}
    names = {}
    for key, ext in (("F.Cu", "gtl"), ("In1.Cu", "g1"), ("In2.Cu", "g2"), ("B.Cu", "gbl"), ("F.Mask", "gts"),
                     ("B.Mask", "gbs"), ("F.Paste", "gtp"), ("B.Paste", "gbp"), ("F.Silk", "gto"), ("B.Silk", "gbo"),
                     ("Edge", "gm1")):
        L[key], names[key] = layer(ext)

    # ---- edge
    bb = [o.bb for o in L["Edge"]]
    ex0, ey0 = min(b[0] for b in bb), min(b[1] for b in bb)
    ex1, ey1 = max(b[2] for b in bb), max(b[3] for b in bb)
    w, h = ex1 - ex0, ey1 - ey0
    rep["edge_mm"] = [round(w, 3), round(h, 3)]   # includes the 0.05 line width
    if abs(w - 150.05) > 0.06 or abs(h - 94.05) > 0.06:
        fails.append(f"edge: Edge.Cuts extent {w:.3f} x {h:.3f} (expect 150 x 94 + line width)")

    def g(x, y):   # KiCad -> Gerber
        return (x, -y)

    # ---- pads for "inside an SMD pad" reasons
    pads = []
    for fp in board["footprints"]:
        for p in fp["pads"]:
            if p["num"] and p["w"]:
                pads.append((fp["ref"], p["num"], pad_poly(fp, p), p))

    def pad_at(x, y):
        for ref, num, poly, p in pads:
            if G.inside((x, y), poly):
                return f"{ref}.{num}"
        return None

    # ---- N18: vias vs masks
    ep_vias = [v for v in board["vias"] if not v["tent_front"] and v["tent_back"]]
    rep["ep_via_count"] = len(ep_vias)
    if len(ep_vias) != 27:
        fails.append(f"ep_tent_bottom: board has {len(ep_vias)} EP vias, expected 27 (routing_notes section 3)")
    ep_rows = []
    for v in ep_vias:
        pad = pad_at(v["x"], v["y"])
        hitb = near(L["B.Mask"], g(v["x"], v["y"]), VIA_R)
        hitf = near(L["F.Mask"], g(v["x"], v["y"]), VIA_R)
        ep_rows.append({"x": v["x"], "y": v["y"], "net": v["net"], "pad": pad, "bmask_openings": len(hitb),
                        "fmask_openings": len(hitf)})
        if hitb:
            fails.append(f"ep_tent_bottom: EP via at ({v['x']}, {v['y']}) {v['net']} has a B.Mask opening")
        if not pad or pad.split(".")[0] not in EP_REFS:
            fails.append(f"ep_tent_bottom: via at ({v['x']}, {v['y']}) marked EP but not inside an EP pad ({pad})")
    rep["ep_vias"] = ep_rows
    untented = []
    for v in board["vias"]:
        if v in ep_vias:
            continue
        for side in ("F.Mask", "B.Mask"):
            hit = near(L[side], g(v["x"], v["y"]), VIA_R)
            if hit:
                # whose opening is it? the nearest pad whose copper the via copper reaches (pad half-size + via r)
                cand = []
                for ref, num, poly, p in pads:
                    dd = G.dist((v["x"], v["y"]), poly)
                    if dd < VIA_R + 0.05:
                        cand.append((dd, ref, num, p["net"]))
                cand.sort()
                same = [c for c in cand if c[3] == v["net"]]
                untented.append({"x": v["x"], "y": v["y"], "net": v["net"], "side": side,
                                 "pad": f"{same[0][1]}.{same[0][2]} ({same[0][3]})" if same else None,
                                 "other_net_pads": [f"{c[1]}.{c[2]} ({c[3]})" for c in cand if c[3] != v["net"]]})
                if not same or any(c[3] != v["net"] for c in cand):
                    fails.append(f"via_untented: via ({v['x']}, {v['y']}) {v['net']} exposed in a {side} opening "
                                 f"that is not only its own net's pad: {cand}")
    rep["other_untented_vias"] = untented
    rep["ep_vias_top_in_pad_opening"] = sum(1 for r in ep_rows if r["fmask_openings"])

    # ---- N18: EP windowpane paste
    ep_rep = []
    paste = [o for o in L["F.Paste"] if o.dark]
    for fp in board["footprints"]:
        if fp["ref"] not in EP_REFS:
            continue
        vias_in = [v for v in ep_vias if (pad_at(v["x"], v["y"]) or "").startswith(fp["ref"] + ".")]
        if not vias_in:
            fails.append(f"ep_paste: {fp['ref']} has no EP vias")
            continue
        epnum = pad_at(vias_in[0]["x"], vias_in[0]["y"]).split(".", 1)[1]
        ep = [p for p in fp["pads"] if p["num"] == epnum][0]
        poly = [g(x, y) for x, y in pad_poly(fp, ep)]
        a_pad = G.area(poly)
        wins = [o for o in paste if G.inside(((o.bb[0] + o.bb[2]) / 2, (o.bb[1] + o.bb[3]) / 2), poly)]
        for o in wins:   # a window must not cover a drill
            for v in vias_in:
                if any(G.inside(g(v["x"], v["y"]), pl) for pl in o.polys):
                    fails.append(f"ep_paste: {fp['ref']} paste aperture covers the via at ({v['x']}, {v['y']})")
        a_win = sum(G.area(pl) for o in wins for pl in o.polys)
        clear = min((o.dist(g(v["x"], v["y"])) - v["drill"] / 2 for o in wins for v in vias_in), default=None)
        ep_rep.append({"ref": fp["ref"], "ep_pad": epnum, "vias": len(vias_in), "paste_windows": len(wins),
                       "coverage_pct": round(100 * a_win / a_pad, 1), "min_window_to_drill_mm": round(clear, 3)
                       if clear is not None else None})
        if len(wins) < 1 or (len(wins) == 1 and G.area(wins[0].polys[0]) > 0.8 * a_pad):
            fails.append(f"ep_paste: {fp['ref']} EP has {len(wins)} paste aperture(s), not a windowpane")
        if clear is None or clear < PASTE_KEEP - 1e-3:
            fails.append(f"ep_paste: {fp['ref']} paste {clear} mm from a via drill (< {PASTE_KEEP})")
    rep["ep_paste"] = ep_rep

    # ---- drill files vs board
    hits = []
    for f in sorted(glob.glob(str(GER / "*.drl"))):
        plated = "NPTH" not in pathlib.Path(f).name
        for x, y, d, slot in G.read_excellon(f)["hits"]:
            hits.append({"x": x, "y": y, "d": d, "slot": slot, "plated": plated, "used": False})
    idx = {}
    for hh in hits:   # index by hole centre (a slot by the middle of its two G85 end points)
        cx, cy = (hh["x"], hh["y"]) if hh["slot"] is None else ((hh["x"] + hh["slot"][0]) / 2, (hh["y"] + hh["slot"][1]) / 2)
        idx.setdefault((round(cx, 2), round(cy, 2)), []).append(hh)
    census = {}
    for hb in board["holes"]:
        gx, gy = g(hb["x"], hb["y"])
        d = min(hb["dx"], hb["dy"])
        slot = abs(hb["dx"] - hb["dy"]) > 1e-3
        key = (round(d, 3), hb["plated"], slot)
        census.setdefault(key, [0, 0])[0] += 1
        cand = []
        for dx in (-0.01, 0, 0.01):
            for dy in (-0.01, 0, 0.01):
                cand += idx.get((round(gx + dx, 2), round(gy + dy, 2)), [])
        m = None
        for hh in cand:
            if hh["used"] or hh["plated"] != hb["plated"] or abs(hh["d"] - d) > 0.001:
                continue
            if slot:
                if hh["slot"] is None:
                    continue
                cx, cy = (hh["x"] + hh["slot"][0]) / 2, (hh["y"] + hh["slot"][1]) / 2
                L_ = math.hypot(hh["slot"][0] - hh["x"], hh["slot"][1] - hh["y"]) + d
                if math.hypot(cx - gx, cy - gy) > 0.005 or abs(L_ - max(hb["dx"], hb["dy"])) > 0.005:
                    continue
            elif hh["slot"] is not None or math.hypot(hh["x"] - gx, hh["y"] - gy) > 0.005:
                continue
            m = hh
            break
        if m is None:
            fails.append(f"drill: board hole {hb['owner']} at ({hb['x']}, {hb['y']}) d {d} "
                         f"{'PTH' if hb['plated'] else 'NPTH'}{' slot' if slot else ''} not in the drill files")
        else:
            m["used"] = True
            census[key][1] += 1
    extra = [hh for hh in hits if not hh["used"]]
    for hh in extra:
        fails.append(f"drill: drill-file hit ({hh['x']}, {hh['y']}) d {hh['d']} is not a board hole")
    rep["drill_census"] = [{"dia_mm": k[0], "plated": k[1], "slot": k[2], "board": v[0], "drill_file": v[1]}
                           for k, v in sorted(census.items())]
    rep["drill_total"] = {"board": len(board["holes"]), "drill_files": len(hits)}

    # ---- renders
    PNG.mkdir(exist_ok=True)
    S = 12.0   # px per mm
    W, H = int((ex1 - ex0 + 4) * S), int((ey1 - ey0 + 4) * S)

    def px(p):
        return ((p[0] - ex0 + 2) * S, (ey1 + 2 - p[1]) * S)

    def paint(img, objs, on, off=0, mirror=False):
        d = ImageDraw.Draw(img)
        for o in objs:
            for pl in o.polys:
                if len(pl) > 2:
                    d.polygon([px(p) for p in pl], fill=on if o.dark else off)
        return img

    holes = [(hh["x"], hh["y"], hh["d"], hh["slot"]) for hh in hits]

    def drill(img, col):
        d = ImageDraw.Draw(img)
        for x, y, dd, sl in holes:
            pts = G.capsule(x, y, *(sl if sl else (x, y)), dd / 2)
            d.polygon([px(p) for p in pts], fill=col)

    for key in L:
        im = Image.new("L", (W, H), 0)
        paint(im, L[key], 255)
        if key == "Edge":
            pass
        elif "Cu" in key:
            drill(im, 0)
        if key.startswith("B.") or key == "B.Silk":
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        im.save(PNG / f"{key.replace('.', '_')}.png")

    def composite(side):
        cu, mask, silk = (("F.Cu", "F.Mask", "F.Silk") if side == "top" else ("B.Cu", "B.Mask", "B.Silk"))
        board_m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(board_m).rounded_rectangle([px((ex0, ey1)), px((ex1, ey0))], radius=2 * S, fill=255)
        cu_m = paint(Image.new("L", (W, H), 0), L[cu], 255)
        mk_m = paint(Image.new("L", (W, H), 0), L[mask], 255)
        sk_m = paint(Image.new("L", (W, H), 0), L[silk], 255)
        img = Image.new("RGB", (W, H), (30, 30, 30))
        img.paste((20, 90, 40), mask=board_m)           # solder mask over FR4
        img.paste((40, 140, 60), mask=cu_m)             # copper under mask
        img.paste((200, 170, 90), mask=mk_m)            # mask opening, bare FR4
        both = Image.composite(cu_m, Image.new("L", (W, H), 0), mk_m)
        img.paste((230, 190, 40), mask=both)            # exposed copper (ENIG)
        img.paste((245, 245, 245), mask=sk_m)
        drill(img, (0, 0, 0))
        if side == "bottom":
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        img.save(PNG / f"composite_{side}.png")
    composite("top")
    composite("bottom")

    # N18 detail: per EP part, F.Paste (white) over F.Cu (grey) and B.Mask (white) with the via drills (red)
    tiles = []
    for e in ep_rep:
        fp = [f for f in board["footprints"] if f["ref"] == e["ref"]][0]
        cx, cy = g(fp["x"], fp["y"])
        half = 3.0
        tile_s = 60
        tw = int(2 * half * tile_s)

        def tpx(p, cx=cx, cy=cy):
            return ((p[0] - cx + half) * tile_s, (cy + half - p[1]) * tile_s)
        pair = []
        for lay, under in (("F.Paste", "F.Cu"), ("B.Mask", "B.Cu")):
            im = Image.new("RGB", (tw, tw), (0, 0, 0))
            d = ImageDraw.Draw(im)
            for o in L[under]:
                if o.dark and o.dist((cx, cy)) < half * 1.5:
                    for pl in o.polys:
                        d.polygon([tpx(p) for p in pl], fill=(90, 90, 90))
            for o in L[lay]:
                if o.dark and o.dist((cx, cy)) < half * 1.5:
                    for pl in o.polys:
                        d.polygon([tpx(p) for p in pl], fill=(240, 240, 240))
            for v in ep_vias:
                vx, vy = g(v["x"], v["y"])
                if abs(vx - cx) < half and abs(vy - cy) < half:
                    for rr, col in ((VIA_R, (255, 120, 0)), (v["drill"] / 2, (255, 0, 0))):
                        d.ellipse([tpx((vx - rr, vy + rr)), tpx((vx + rr, vy - rr))], outline=col, width=2)
            d.text((4, 4), f"{e['ref']} {lay}", fill=(255, 255, 0))
            pair.append(im)
        tiles.append(pair)
    if tiles:
        tw = tiles[0][0].width
        sheet = Image.new("RGB", (4 * tw + 30, ((len(tiles) + 1) // 2) * (tw + 10)), (40, 40, 40))
        for i, (a, b) in enumerate(tiles):
            x0 = (i % 2) * (2 * tw + 20)
            y0 = (i // 2) * (tw + 10)
            sheet.paste(a, (x0, y0))
            sheet.paste(b, (x0 + tw + 5, y0))
        sheet.save(PNG / "n18_ep_detail.png")

    # ---- report
    rep["files"] = names
    rep["fails"] = fails
    (FAB / "fab_check.json").write_text(json.dumps(rep, indent=1))
    md = ["# Fabrication file checks (scripts/check_fab.py, parsed from out/fab/gerbers)", "",
          f"Edge.Cuts extent (incl. line width): {rep['edge_mm'][0]} x {rep['edge_mm'][1]} mm", "",
          "## N18: thermal-pad (EP) vias", "",
          f"- EP vias on the board (front untented, back tented): **{len(ep_vias)}**",
          f"- EP vias touching a B.Mask opening in `{names['B.Mask']}`: **{sum(1 for r in ep_rows if r['bmask_openings'])}** (must be 0: tented)",
          f"- EP vias inside the top EP pad's own mask opening (expected by design, exposed in the pad): {rep['ep_vias_top_in_pad_opening']}",
          f"- Other vias touching any mask opening: {len(untented)}"
          + " (each one a via of the same net touching that pad's copper, exposed in the pad's own opening):"] + [
              f"  - ({u['x']}, {u['y']}) {u['net']} {u['side']}: pad {u['pad']}" for u in untented] + [
          "", "| EP part | EP pad | vias | F.Paste windows | paste / pad area | min window-to-drill (mm, >= 0.075) |",
          "|---|---|---|---|---|---|"]
    for e in ep_rep:
        md.append(f"| {e['ref']} | {e['ep_pad']} | {e['vias']} | {e['paste_windows']} | {e['coverage_pct']} % | {e['min_window_to_drill_mm']} |")
    md += ["", "## Drill files vs board", "", "| hole dia (mm) | plated | slot | board | drill files |", "|---|---|---|---|---|"]
    for c in rep["drill_census"]:
        md.append(f"| {c['dia_mm']} | {'PTH' if c['plated'] else 'NPTH'} | {'yes' if c['slot'] else ''} | {c['board']} | {c['drill_file']} |")
    md += ["", f"Total: board {rep['drill_total']['board']}, drill files {rep['drill_total']['drill_files']}", "",
           "Renders (looked at): `out/fab/gerber_png/composite_top.png`, `composite_bottom.png` (bottom seen from below), "
           "one PNG per Gerber layer, `n18_ep_detail.png` (per EP part: F.Paste over F.Cu and B.Mask over B.Cu; "
           "red = via drill, orange = via copper).", "",
           f"**Result: {'PASS' if not fails else 'FAIL'}**"] + [f"- {f}" for f in fails]
    (FAB / "fab_check.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
