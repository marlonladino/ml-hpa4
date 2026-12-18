# ADR-006 — KiCad editing tooling

Status: proposed. Date: 2026-12-14.

## Context
The brief suggests a KiCad MCP server for Claude Code, with a fallback to Python S-expression editing + `kicad-cli`.

## Decision
Use the fallback: **kiutils** (Python, installed in `.venv`) to generate and edit `.kicad_sch` / `.kicad_pcb`, and **kicad-cli 10.0.9** (`~/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`) for ERC, DRC, netlist, Gerber/drill, BOM/CPL, STEP and renders. Symbols/footprints/3D come from `easyeda2kicad` into `hw/libs/lcsc/`.

## Reasons
- The `claude` CLI is not on this machine's PATH, so the plugin cannot be installed from the shell here.
- Scripts are reproducible and diffable in git, and every design step re-runs from `design/netlist_spec.yaml`.
- Gate 0 proved kicad-cli creates, ERCs and DRCs a project on this machine.

## Revisit if
Scripted placement/routing becomes the bottleneck in Phase 4. An MCP server (or KiCad's IPC API, Python `kicad-python`) can then be added without changing the file formats.
