import math
from ai_generated.units import parse_value

TYPE = "K"
NODES = ["inductor 1", "inductor 2"]
VALUE = "coupling k"
LINKS = True            # its fields name two inductors, not nodes

# A coupling joins two inductors' magnetic fields, like the two windings of a transformer. It has no
# current and no stamp of its own: it gives the inductors their mutual inductance M = k * sqrt(L1 * L2),
# and they do the rest (see couple_up in inductor.py).

def parse(name, spec, i):
    if "$" in spec:
        raise ValueError(f"Line {i + 1}: a coupling can't use signal variables")
    k = parse_value(spec)
    if not -1 < k < 1:
        raise ValueError(f"Line {i + 1}: a coupling's k must be between -1 and 1, not including them (use 0.999 for a near-perfect transformer)")
    return {"value": k}

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    pass

def stamp_rhs(b, comp, node_index, x, t, dt, sim_time):
    pass                    # only adds to the matrix

def current(comp, x, node_index, dt):
    return 0.0

def kcl(F, comp, x, node_index, dt):
    pass

def link(comp, by_name):
    i = comp["line"]
    pair = []
    for name in comp["links"]:
        if name not in by_name:
            raise ValueError(f"Line {i + 1}: {comp['name']} couples '{name}', but there is no component with that name")
        other = by_name[name]
        if other["type"] != "L":
            raise ValueError(f"Line {i + 1}: {comp['name']} couples '{name}', which isn't an inductor")
        if "expr" in other:
            raise ValueError(f"Line {i + 1}: {comp['name']} couples {name}, whose value follows a signal; a coupled inductor's value must be fixed")
        pair.append(other)
    first, second = pair
    if first is second:
        raise ValueError(f"Line {i + 1}: {comp['name']} couples {first['name']} with itself")
    for other, m, by in first.get("mutual", []):
        if other is second:
            raise ValueError(f"Line {i + 1}: {first['name']} and {second['name']} are already coupled by another line")
    m = comp["value"] * math.sqrt(first["value"] * second["value"])
    first.setdefault("mutual", []).append((second, m, comp))       # (the other inductor, M, this coupling)
    second.setdefault("mutual", []).append((first, m, comp))