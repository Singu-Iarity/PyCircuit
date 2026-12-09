from components._shared import voltage, add_currents
from parsing import read_model

TYPE = "M"
NONLINEAR = True
NODES = ["drain", "gate", "source"]
VALUE = "NMOS(...) or PMOS(...)"

GMIN = 1e-12

def square_law(comp, vgs, vds):
    vov = vgs - comp["vth"]
    k = comp["k"]
    lam = comp["lambda"]
    if vov <= 0:
        return 0.0, 0.0, 0.0
    if vds < vov:
        base = k * (vov * vds - vds ** 2 / 2)
        return base * (1 + lam * vds), k * vds * (1 + lam * vds), k * (vov - vds) * (1 + lam * vds) + base * lam
    base = k / 2 * vov ** 2
    return base * (1 + lam * vds), k * vov * (1 + lam * vds), base * lam

def curve(comp, vg, vd, vs):
    sign = comp["sign"]
    vg, vd, vs = sign * vg, sign * vd, sign * vs
    if vd >= vs:
        i, gm, gds = square_law(comp, vg - vs, vd - vs)
        slopes = (gm, gds, -gm - gds)
    else:
        i, gm, gds = square_law(comp, vg - vd, vs - vd)
        i = -i
        slopes = (-gm, gm + gds, -gds)
    return sign * i, slopes

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    rows = [node_index.get(node) for node in comp["nodes"]]
    v = [x[r] if r is not None else 0.0 for r in rows]
    i, slopes = curve(comp, v[1], v[0], v[2])
    order = (rows[1], rows[0], rows[2])
    i_eq = i - slopes[0] * v[1] - slopes[1] * v[0] - slopes[2] * v[2]
    drain, gate, source = rows
    for row, direction in [(drain, 1), (source, -1)]:
        if row is None:
            continue
        for col, g in zip(order, slopes):
            if col is not None:
                A[row][col] += direction * g
        b[row] -= direction * i_eq
    leak(A, drain, source)
    leak(A, gate, source)

def leak(A, a, b):
    if a is not None:
        A[a][a] += GMIN
    if b is not None:
        A[b][b] += GMIN
    if a is not None and b is not None:
        A[a][b] -= GMIN
        A[b][a] -= GMIN

def current(comp, x, node_index, dt):
    vd, vg, vs = [voltage(node, x, node_index) for node in comp["nodes"]]
    return curve(comp, vg, vd, vs)[0]

def kcl(F, comp, x, node_index, dt):
    vd, vg, vs = [voltage(node, x, node_index) for node in comp["nodes"]]
    i = curve(comp, vg, vd, vs)[0] + GMIN * (vd - vs)
    leak = GMIN * (vg - vs)
    add_currents(F, comp, node_index, [i, leak, -i - leak])

MOSFET_DEFAULTS = {"NMOS": (2.0, 0.1), "PMOS": (-2.0, 0.1)}     # threshold (V) and K (A/V^2), roughly a 2N7000 / BS250

def parse(name, spec, i):
    model, args = read_model(spec, i, "a MOSFET's")
    if model not in MOSFET_DEFAULTS:
        raise ValueError(f"Line {i + 1}: '{spec}' isn't a MOSFET type (NMOS or PMOS)")
    if len(args) == 0:
        vth, k = MOSFET_DEFAULTS[model]
        lam = 0.0
    elif len(args) in [2, 3]:
        vth, k = args[0], args[1]
        lam = args[2] if len(args) == 3 else 0.0
    else:
        raise ValueError(f"Line {i + 1}: {model} takes no settings, or (threshold K) or (threshold K lambda), like {model}({'-' if model == 'PMOS' else ''}2 1m)")
    if k <= 0 or lam < 0:
        raise ValueError(f"Line {i + 1}: a MOSFET's K must be greater than 0, and lambda can't be negative")
    sign = 1 if model == "NMOS" else -1
    # a PMOS is worked out as an NMOS with every voltage flipped, so its threshold is flipped too
    return {"sign": sign, "vth": sign * vth, "k": k, "lambda": lam}