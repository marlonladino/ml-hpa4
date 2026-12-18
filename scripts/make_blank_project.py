#!/usr/bin/env python3
"""Create a minimal blank KiCad project (used by check_env.sh for Gate 0).

Writes <dir>/<name>.kicad_pro, .kicad_sch and .kicad_pcb using the KiCad 8
file format, which KiCad 10 opens and upgrades on save.
Usage: make_blank_project.py <dir>   (project name = basename of dir)
"""
import json
import pathlib
import sys
import uuid

out = pathlib.Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
name = out.name

(out / f"{name}.kicad_pro").write_text(json.dumps({"meta": {"filename": f"{name}.kicad_pro", "version": 1}}, indent=2))

(out / f"{name}.kicad_sch").write_text(
    f'(kicad_sch (version 20231120) (generator "hpa4_scripts") (generator_version "8.0")\n'
    f'  (uuid "{uuid.uuid4()}")\n  (paper "A4")\n  (lib_symbols)\n'
    f'  (sheet_instances (path "/" (page "1")))\n)\n'
)

(out / f"{name}.kicad_pcb").write_text(
    '(kicad_pcb (version 20240108) (generator "hpa4_scripts") (generator_version "8.0")\n'
    '  (general (thickness 1.6) (legacy_teardrops no))\n  (paper "A4")\n'
    '  (layers\n'
    '    (0 "F.Cu" signal) (31 "B.Cu" signal)\n'
    '    (36 "B.SilkS" user "B.Silkscreen") (37 "F.SilkS" user "F.Silkscreen")\n'
    '    (38 "B.Mask" user) (39 "F.Mask" user) (44 "Edge.Cuts" user)\n'
    '  )\n  (setup (pad_to_mask_clearance 0))\n  (net 0 "")\n)\n'
)
print(out)
