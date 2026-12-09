import math

VT = 0.025865
EXP_LIMIT = 40
GMIN = 1e-12

def limited_exp(u):
    if u <= EXP_LIMIT:
        value = math.exp(u)
        return value, value
    edge = math.exp(EXP_LIMIT)
    return edge * (1 + u - EXP_LIMIT), edge

def current(comp, v):
    nvt = comp["n"] * VT
    e, e_slope = limited_exp(v / nvt)
    i = comp["Is"] * (e - 1)
    g = comp["Is"] * e_slope / nvt
    if comp["bv"] is not None:
        e, e_slope = limited_exp(-(v + comp["bv"]) / nvt)
        i -= comp["ibv"] * e
        g += comp["ibv"] * e_slope / nvt
    return i + GMIN * v, g + GMIN

def stamp(A, b, comp, node_index, x):
    ia = node_index.get(comp["nodes"][0])
    ib = node_index.get(comp["nodes"][1])
    v = 0.0
    if ia is not None:
        v += x[ia]
    if ib is not None:
        v -= x[ib]
    i, g = current(comp, v)
    i_eq = i - g * v
    if ia is not None:
        A[ia][ia] += g
        b[ia] -= i_eq
    if ib is not None:
        A[ib][ib] += g
        b[ib] += i_eq
    if ia is not None and ib is not None:
        A[ia][ib] -= g
        A[ib][ia] -= g