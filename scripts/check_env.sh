#!/usr/bin/env bash
# Gate 0: print toolchain versions; exit non-zero if a REQUIRED tool is missing.
# Usage: scripts/check_env.sh   (optionally PYTHON=/path/to/python3)
set -u
cd "$(dirname "$0")/.."

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in .venv/bin/python python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$c" >/dev/null 2>&1; then PY="$(command -v "$c")"; break; fi
  done
fi

fail=0
ok()   { printf "  [ OK ] %-22s %s\n" "$1" "$2"; }
bad()  { printf "  [FAIL] %-22s %s\n" "$1" "$2"; fail=1; }
warn() { printf "  [WARN] %-22s %s\n" "$1" "$2"; }

echo "== ML-HPA4 environment check ($(date -u +%Y-%m-%dT%H:%M:%SZ)) =="

# --- KiCad -------------------------------------------------------------------
KICAD_CLI="$(command -v kicad-cli || true)"
for d in /Applications "$HOME/Applications"; do
  [ -z "$KICAD_CLI" ] && [ -x "$d/KiCad/KiCad.app/Contents/MacOS/kicad-cli" ] && \
    KICAD_CLI="$d/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
done
if [ -n "$KICAD_CLI" ]; then
  v="$("$KICAD_CLI" version 2>/dev/null)"
  case "$v" in 10.*) ok kicad-cli "$v ($KICAD_CLI)";; *) bad kicad-cli "found $v, need 10.x";; esac
else bad kicad-cli "not found (install KiCad 10)"; fi

# --- Python + libraries ------------------------------------------------------
if [ -n "$PY" ]; then
  pv="$("$PY" -c 'import sys;print("%d.%d.%d"%sys.version_info[:3])')"
  if "$PY" -c 'import sys;sys.exit(sys.version_info<(3,10))'; then ok python "$pv ($PY)"
  else bad python "$pv ($PY) — need >= 3.10 for build123d"; fi
  for mod in numpy kiutils build123d yaml requests; do
    v="$("$PY" -c "import $mod as m;print(getattr(m,'__version__','ok'))" 2>/dev/null)"
    if [ -n "$v" ]; then ok "py:$mod" "$v"; else bad "py:$mod" "not importable"; fi
  done
else bad python "not found"; fi

# --- easyeda2kicad -----------------------------------------------------------
E2K="$(command -v easyeda2kicad || true)"
[ -z "$E2K" ] && [ -x .venv/bin/easyeda2kicad ] && E2K=.venv/bin/easyeda2kicad
if [ -n "$E2K" ]; then ok easyeda2kicad "$("$PY" -c 'import importlib.metadata as m;print(m.version("easyeda2kicad"))' 2>/dev/null) ($E2K)"
else bad easyeda2kicad "not found (pip install easyeda2kicad)"; fi

# --- Optional tools ----------------------------------------------------------
if command -v ngspice >/dev/null; then ok ngspice "$(ngspice -v 2>/dev/null | grep -m1 -o 'ngspice-[0-9.]*')"
else warn ngspice "not found (optional)"; fi
if java -version >/dev/null 2>&1; then ok java "$(java -version 2>&1 | head -1)"
else warn java "no runtime (needed only for Freerouting)"; fi
FR="$(ls tools/freerouting*.jar 2>/dev/null | head -1)"
if [ -n "$FR" ]; then ok freerouting "$FR"; else warn freerouting "jar not in tools/ (optional)"; fi
if command -v git >/dev/null; then ok git "$(git --version)"; else bad git "not found"; fi

# --- jlcsearch API -----------------------------------------------------------
resp="$(curl -s -m 20 'https://jlcsearch.tscircuit.com/api/search?q=PCM5102A&limit=3&full=true')"
n="$(printf '%s' "$resp" | "${PY:-python3}" -c 'import sys,json;print(len(json.load(sys.stdin)["components"]))' 2>/dev/null)"
if [ -n "$n" ] && [ "$n" -gt 0 ]; then ok jlcsearch "returned $n components for 'PCM5102A'"
else bad jlcsearch "no JSON / no results"; fi

# --- KiCad can create & check a blank project --------------------------------
if [ -n "$KICAD_CLI" ] && [ -n "$PY" ]; then
  tmp="$(mktemp -d)"
  if "$PY" scripts/make_blank_project.py "$tmp/blank" >/dev/null 2>&1 && \
     "$KICAD_CLI" sch erc -o "$tmp/erc.rpt" "$tmp/blank/blank.kicad_sch" >/dev/null 2>&1 && \
     "$KICAD_CLI" pcb drc -o "$tmp/drc.rpt" "$tmp/blank/blank.kicad_pcb" >/dev/null 2>&1; then
    ok kicad-blank "created + ERC/DRC ran on blank project"
  else bad kicad-blank "could not create/check blank project"; fi
  rm -rf "$tmp"
fi

echo
if [ $fail -eq 0 ]; then echo "GATE 0 ENV CHECK: PASS"; else echo "GATE 0 ENV CHECK: FAIL"; fi
exit $fail
