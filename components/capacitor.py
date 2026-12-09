from components._shared import across, add_currents
from parsing import read_positive

TYPE = "C"
NONLINEAR = False

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    g = 2 * comp["value"] / dt
    i_eq = 2 * comp["q_prev"] / dt + comp["i_prev"]
    node_1 = comp["nodes"][0]
    node_2 = comp["nodes"][1]
    ia = node_index.get(node_1)
    ib = node_index.get(node_2)
    if ia is not None:
        b[ia] += i_eq
        A[ia][ia] += g
    if ib is not None:
        b[ib] -= i_eq
        A[ib][ib] += g
    if ia is not None and ib is not None:
        A[ia][ib] -= g
        A[ib][ia] -= g

def current(comp, x, node_index, dt):
    if dt is None:
        return comp["i_prev"]
    return 2 * (comp["value"] * across(comp, x, node_index) - comp["q_prev"]) / dt - comp["i_prev"]

def kcl(F, comp, x, node_index, dt):
    i = current(comp, x, node_index, dt)
    add_currents(F, comp, node_index, [i, -i])

def parse(name, spec, i):
    return read_positive(name, spec, i)