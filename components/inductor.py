from components._shared import across, add_currents
from parsing import read_positive

TYPE = "L"
POSITIVE = True

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    g = dt / (2 * comp["value"])
    i_eq = (comp["phi_prev"] + dt / 2 * comp["v_prev"]) / comp["value"]
    node_1 = comp["nodes"][0]
    node_2 = comp["nodes"][1]
    ia = node_index.get(node_1)
    ib = node_index.get(node_2)
    if ia is not None:
        b[ia] -= i_eq
        A[ia][ia] += g
    if ib is not None:
        b[ib] += i_eq
        A[ib][ib] += g
    if ia is not None and ib is not None:
        A[ia][ib] -= g
        A[ib][ia] -= g

def current(comp, x, node_index, dt):
    if dt is None:
        return comp["i_prev"]
    return (comp["phi_prev"] + dt / 2 * (across(comp, x, node_index) + comp["v_prev"])) / comp["value"]

def kcl(F, comp, x, node_index, dt):
    i = current(comp, x, node_index, dt)
    add_currents(F, comp, node_index, [i, -i])

def parse(name, spec, i):
    return read_positive(name, spec, i)

def start(comp):
    comp["phi_prev"] = 0.0
    comp["i_prev"] = 0.0
    comp["v_prev"] = 0.0

def start_step(comp, x, node_index, h, settling):
    v = across(comp, x, node_index)
    if settling:
        comp["phi_prev"] = comp["phi_prev"] + h * v
        comp["i_prev"] = comp["phi_prev"] / comp["value"]
    else:
        comp["v_prev"] = v

def accept(comp, x, node_index, dt):
    v_now = across(comp, x, node_index)
    comp["phi_prev"] = comp["phi_prev"] + dt / 2 * (v_now + comp["v_prev"])
    comp["i_prev"] = comp["phi_prev"] / comp["value"]
    comp["v_prev"] = v_now