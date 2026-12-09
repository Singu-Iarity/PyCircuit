from components._shared import voltage, add_currents
from components.diode import limited_exp, VT

TYPE = "Q"
NONLINEAR = True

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