import math
from components._shared import across, add_currents
from parsing import read_model

TYPE = "D"
NONLINEAR = True

VT = 0.025865
EXP_LIMIT = 40
GMIN = 1e-12

def limited_exp(u):
    if u <= EXP_LIMIT:
        value = math.exp(u)
        return value, value
    edge = math.exp(EXP_LIMIT)
    return edge * (1 + u - EXP_LIMIT), edge

def curve(comp, v):
    nvt = comp["n"] * VT
    e, e_slope = limited_exp(v / nvt)
    i = comp["Is"] * (e - 1)
    g = comp["Is"] * e_slope / nvt
    if comp["bv"] is not None:
        e, e_slope = limited_exp(-(v + comp["bv"]) / nvt)
        i -= comp["ibv"] * e
        g += comp["ibv"] * e_slope / nvt
    return i + GMIN * v, g + GMIN

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    ia = node_index.get(comp["nodes"][0])
    ib = node_index.get(comp["nodes"][1])
    v = across(comp, x, node_index)
    i, g = curve(comp, v)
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

def current(comp, x, node_index, dt):
    return curve(comp, across(comp, x, node_index))[0]

def kcl(F, comp, x, node_index, dt):
    i = current(comp, x, node_index, dt)
    add_currents(F, comp, node_index, [i, -i])

DIODE_DEFAULTS = (2.52e-9, 1.752)      # Is and n of a 1N4148, a common small diode

def parse(name, spec, i):
    model, args = read_model(spec, i, "a diode's")
    Is, n = DIODE_DEFAULTS
    bv = None
    if model == "DIODE":
        if len(args) not in [0, 2]:
            raise ValueError(f"Line {i + 1}: DIODE takes no settings, or (Is n) like DIODE(1n 1.8)")
        if len(args) == 2:
            Is, n = args
    elif model == "ZENER":
        if len(args) not in [1, 3]:
            raise ValueError(f"Line {i + 1}: ZENER needs (breakdown voltage), or (breakdown Is n) like ZENER(5.1 1n 1.8)")
        bv = args[0]
        if len(args) == 3:
            Is, n = args[1], args[2]
        if bv <= 0:
            raise ValueError(f"Line {i + 1}: a ZENER's breakdown voltage must be greater than 0")
    else:
        raise ValueError(f"Line {i + 1}: '{spec}' isn't a diode type (DIODE or ZENER)")
    if Is <= 0 or n <= 0:
        raise ValueError(f"Line {i + 1}: a diode's Is and n must be greater than 0")
    return {"Is": Is, "n": n, "bv": bv, "ibv": 1e-3}
