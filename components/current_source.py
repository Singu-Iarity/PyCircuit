from components.voltage_source import source_value, parse, start, start_step, accept
from components._shared import add_currents

TYPE = "I"
NONLINEAR = False

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    stamp_rhs(b, comp, node_index, x, t, dt, sim_time)       # a current source only adds to b

def stamp_rhs(b, comp, node_index, x, t, dt, sim_time):
    I = source_value(comp, t, dt, sim_time)
    comp["i_now"] = I
    ia = node_index.get(comp["nodes"][0])
    ib = node_index.get(comp["nodes"][1])
    if ia is not None:
        b[ia] -= I
    if ib is not None:
        b[ib] += I

def current(comp, x, node_index, dt):
    return comp["i_now"]

def kcl(F, comp, x, node_index, dt):
    i = current(comp, x, node_index, dt)
    add_currents(F, comp, node_index, [i, -i])


def depends_on(comp, node_index):
    return []