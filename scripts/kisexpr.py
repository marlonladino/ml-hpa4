"""Minimal S-expression reader/writer and KiCad symbol-library helpers (used by gen_schematic.py)."""
import math
import pathlib
import re

KICAD_SHARE = pathlib.Path.home() / "Applications/KiCad/KiCad.app/Contents/SharedSupport"


class Q(str):
    """A quoted string atom."""


_tok = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))', re.S)


def parse(text):
    stack, cur = [], []
    pos = 0
    while True:
        m = _tok.match(text, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        if m.group(1):
            stack.append(cur)
            cur = []
        elif m.group(2):
            done = cur
            cur = stack.pop()
            cur.append(done)
        elif m.group(3) is not None:
            cur.append(Q(m.group(3).replace('\\"', '"').replace("\\\\", "\\")))
        else:
            cur.append(m.group(4))
    return cur[0]


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def emit(node, ind=1):
    if not isinstance(node, list):
        return q(node) if isinstance(node, Q) else str(node)
    simple = all(not isinstance(c, list) for c in node)
    if simple:
        return "(" + " ".join(emit(c) for c in node) + ")"
    pad = "\t" * ind
    parts = []
    head = []
    i = 0
    while i < len(node) and not isinstance(node[i], list):
        head.append(emit(node[i]))
        i += 1
    s = "(" + " ".join(head)
    for c in node[i:]:
        parts.append("\n" + pad + emit(c, ind + 1))
    return s + "".join(parts) + "\n" + "\t" * (ind - 1) + ")"


def find(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def first(node, key):
    r = find(node, key)
    return r[0] if r else None


_lib_cache = {}


KICAD_CLI = pathlib.Path.home() / "Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
_upgraded = None


def lib_path(lib):
    """lcsc: a KiCad-normalised copy (kicad-cli sym upgrade) so embedded symbols match the library exactly
    (the easyeda2kicad file is in the 2021 format; KiCad re-derives its arcs on load)."""
    global _upgraded
    if lib == "lcsc":
        import subprocess
        import tempfile
        if _upgraded is None:
            src = pathlib.Path(__file__).resolve().parent.parent / "hw/libs/lcsc/lcsc.kicad_sym"
            _upgraded = pathlib.Path(tempfile.mkdtemp(prefix="hpa4_lcsc_")) / "lcsc.kicad_sym"
            subprocess.run([str(KICAD_CLI), "sym", "upgrade", "--force", "-o", str(_upgraded), str(src)],
                           check=True, capture_output=True)
        return _upgraded
    return KICAD_SHARE / "symbols" / f"{lib}.kicad_sym"


def get_symbol(lib_id):
    """Return the parsed (symbol "Name" ...) node from its library (no 'extends' support needed here)."""
    lib, name = lib_id.split(":", 1)
    if lib not in _lib_cache:
        tree = parse(lib_path(lib).read_text())
        _lib_cache[lib] = {c[1]: c for c in find(tree, "symbol")}
    sym = _lib_cache[lib][name]
    assert not first(sym, "extends"), f"{lib_id} uses extends"
    return sym


def _normalise(node):
    """Old easyeda2kicad syntax -> current: drop (id N), bare 'hide' -> (hide yes)."""
    if not isinstance(node, list):
        return node
    out = []
    for c in node:
        if isinstance(c, list) and c and c[0] == "id" and node and node[0] == "property":
            continue
        if c == "hide" and node[0] == "effects":
            out.append(["hide", "yes"])
            continue
        out.append(_normalise(c))
    return out


def embedded(lib_id):
    """Deep copy of a library symbol renamed for a schematic's lib_symbols section."""
    import copy
    s = _normalise(copy.deepcopy(get_symbol(lib_id)))
    s[1] = Q(lib_id)
    return s


def pins(lib_id):
    """[(number, name, x, y, angle, length, type)] in library coordinates (y up)."""
    out = []

    def walk(n):
        for c in n:
            if isinstance(c, list):
                if c and c[0] == "pin":
                    at = first(c, "at")
                    ln = first(c, "length")
                    out.append((str(first(c, "number")[1]), str(first(c, "name")[1]), float(at[1]), float(at[2]),
                                float(at[3]) if len(at) > 3 else 0.0, float(ln[1]) if ln else 0.0, c[1]))
                else:
                    walk(c)
    walk(get_symbol(lib_id))
    return out


def body_bbox(lib_id):
    """Approximate graphic bounding box (lib coords): xmin, ymin, xmax, ymax."""
    xs, ys = [], []

    def add(x, y):
        xs.append(float(x))
        ys.append(float(y))

    def walk(n):
        for c in n:
            if not isinstance(c, list) or not c:
                continue
            if c[0] == "rectangle":
                add(*first(c, "start")[1:3])
                add(*first(c, "end")[1:3])
            elif c[0] == "polyline" or c[0] == "bezier":
                for xy in find(first(c, "pts"), "xy"):
                    add(*xy[1:3])
            elif c[0] == "circle":
                cx, cy = map(float, first(c, "center")[1:3])
                r = float(first(c, "radius")[1])
                add(cx - r, cy - r)
                add(cx + r, cy + r)
            elif c[0] == "arc":
                for k in ("start", "mid", "end"):
                    e = first(c, k)
                    if e:
                        add(*e[1:3])
            elif c[0] == "pin":
                at = first(c, "at")
                x, y, a = float(at[1]), float(at[2]), float(at[3]) if len(at) > 3 else 0
                ln = float(first(c, "length")[1])
                add(x + ln * math.cos(math.radians(a)), y + ln * math.sin(math.radians(a)))
            elif c[0] == "symbol":
                walk(c)
    walk(get_symbol(lib_id))
    if not xs:
        return (-1, -1, 1, 1)
    return min(xs), min(ys), max(xs), max(ys)


def xf(lx, ly, rot):
    """Library offset -> schematic offset (y down) for a symbol rotation in degrees (CCW)."""
    sx, sy = lx, -ly
    rot %= 360
    if rot == 0:
        return sx, sy
    if rot == 90:
        return sy, -sx
    if rot == 180:
        return -sx, -sy
    if rot == 270:
        return -sy, sx
    raise ValueError(rot)
