"""Convert the YAML inputs the PCB checks need into out/pcb/inputs.json (KiCad's Python has no PyYAML)."""
import json
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
iface = yaml.safe_load((ROOT / "mech/interface.yaml").read_text())
spec = yaml.safe_load((ROOT / "design/netlist_spec.yaml").read_text())
out = ROOT / "out/pcb"
out.mkdir(parents=True, exist_ok=True)
(out / "inputs.json").write_text(json.dumps({
    "interface": iface,
    "decoupling": spec.get("decoupling", {}),
    "test_points": spec.get("test_points", []),
    "nets": {k: v["pins"] for k, v in spec["nets"].items()},
}, indent=1, default=str))
print("wrote", out / "inputs.json")
