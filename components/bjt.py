from components._shared import voltage, add_currents
from components.diode import limited_exp, VT
from parsing import read_model

TYPE = "Q"
NONLINEAR = True
NODES = ["collector", "base", "emitter"]
VALUE = "NPN(...) or PNP(...)"

GMIN = 1e-12

def ebers_moll(comp, vbe, vbc):
    Is = comp["Is"]
    ef, ef_slope = limited_exp(vbe / VT)
    er, er_slope = limited_exp(vbc / VT)
    gf = Is * ef_slope / VT
    gr = Is * er_slope / VT
    fwd = Is * (ef - 1)
    rev = Is * (er - 1)
    early = 1.0
    early_slope = 0.0
    if comp["va"] is not None:
        early = 1 - vbc / comp["va"]
        early_slope = -1 / comp["va"]
    carried = (fwd - rev) * early
    ic = carried - rev / comp["beta_r"] - GMIN * vbc
    ib = fwd / comp["beta"] + rev / comp["beta_r"] + GMIN * (vbe + vbc)
    ic_slopes = (gf * early, -gr * early + (fwd - rev) * early_slope - gr / comp["beta_r"] - GMIN)
    ib_slopes = (gf / comp["beta"] + GMIN, gr / comp["beta_r"] + GMIN)
    return ic, ib, ic_slopes, ib_slopes

def curve(comp, vc, vb, ve):
    sign = comp["sign"]
    ic, ib, (c_be, c_bc), (b_be, b_bc) = ebers_moll(comp, sign * (vb - ve), sign * (vb - vc))
    ic_slopes = (-c_bc, c_be + c_bc, -c_be)
    ib_slopes = (-b_bc, b_be + b_bc, -b_be)
    return sign * ic, sign * ib, ic_slopes, ib_slopes

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    rows = [node_index.get(node) for node in comp["nodes"]]
    v = [voltage(node, x, node_index) for node in comp["nodes"]]
    ic, ib, ic_slopes, ib_slopes = curve(comp, v[0], v[1], v[2])
    ie_slopes = [-(p + q) for p, q in zip(ic_slopes, ib_slopes)]
    for row, i, slopes in [(rows[0], ic, ic_slopes), (rows[1], ib, ib_slopes), (rows[2], -(ic + ib), ie_slopes)]:
        if row is None:
            continue
        i_eq = i - sum(g * vk for g, vk in zip(slopes, v))
        for col, g in zip(rows, slopes):
            if col is not None:
                A[row][col] += g
        b[row] -= i_eq

def current(comp, x, node_index, dt):
    vc, vb, ve = [voltage(node, x, node_index) for node in comp["nodes"]]
    return curve(comp, vc, vb, ve)[0]

def kcl(F, comp, x, node_index, dt):
    vc, vb, ve = [voltage(node, x, node_index) for node in comp["nodes"]]
    ic, ib = curve(comp, vc, vb, ve)[:2]
    add_currents(F, comp, node_index, [ic, ib, -ic - ib])

BJT_DEFAULTS = (100.0, 1e-14)      # beta and Is of a typical small transistor

def parse(name, spec, i):
    model, args = read_model(spec, i, "a transistor's")
    if model not in ["NPN", "PNP"]:
        raise ValueError(f"Line {i + 1}: '{spec}' isn't a transistor type (NPN or PNP)")
    if len(args) > 3:
        raise ValueError(f"Line {i + 1}: {model} takes up to 3 settings, (beta Is Early_voltage), like {model}(200 10f 100)")
    beta, Is = BJT_DEFAULTS
    va = None
    if len(args) >= 1:
        beta = args[0]
    if len(args) >= 2:
        Is = args[1]
    if len(args) == 3:
        va = args[2]
    if beta <= 0 or Is <= 0 or (va is not None and va <= 0):
        raise ValueError(f"Line {i + 1}: a transistor's beta, Is and Early voltage must be greater than 0")
    sign = 1 if model == "NPN" else -1
    return {"sign": sign, "beta": beta, "beta_r": 1.0, "Is": Is, "va": va}