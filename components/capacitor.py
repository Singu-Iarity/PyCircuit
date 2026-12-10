from components._shared import across, add_currents
from parsing import read_positive

TYPE = "C"
POSITIVE = True

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    stamp_rhs(b, comp, node_index, x, t, dt, sim_time)
    g = 2 * comp["value"] / dt
    node_1 = comp["nodes"][0]
    node_2 = comp["nodes"][1]
    ia = node_index.get(node_1)
    ib = node_index.get(node_2)
    if ia is not None:

        A[ia][ia] += g
    if ib is not None:

        A[ib][ib] += g
    if ia is not None and ib is not None:
        A[ia][ib] -= g
        A[ib][ia] -= g

def stamp_rhs(b, comp, node_index, x, t, dt, sim_time):
    i_eq = 2 * comp["q_prev"] / dt + comp["i_prev"]
    ia = node_index.get(comp["nodes"][0])
    ib = node_index.get(comp["nodes"][1])
    if ia is not None:
        b[ia] += i_eq
    if ib is not None:
        b[ib] -= i_eq

def current(comp, x, node_index, dt):
    if dt is None:
        return comp["i_prev"]
    return 2 * (comp["value"] * across(comp, x, node_index) - comp["q_prev"]) / dt - comp["i_prev"]

def kcl(F, comp, x, node_index, dt):
    i = current(comp, x, node_index, dt)
    add_currents(F, comp, node_index, [i, -i])

def parse(name, spec, i):
    return read_positive(name, spec, i)

def start(comp):
    comp["q_prev"] = 0.0
    comp["i_prev"] = 0.0

def start_step(comp, x, node_index, h, settling):
    v = across(comp, x, node_index)
    if settling:
        comp["q_prev"] = comp["value"] * v
    else:
        comp["i_prev"] = (comp["value"] * v - comp["q_prev"]) / h

def accept(comp, x, node_index, dt):
    q_now = comp["value"] * across(comp, x, node_index)
    comp["i_prev"] = 2 * (q_now - comp["q_prev"]) / dt - comp["i_prev"]
    comp["q_prev"] = q_now