from components._shared import across

TYPE = "R"
NONLINEAR = False

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    g = 1 / comp["value"]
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

def current(comp, x, node_index, dt):
    return across(comp, x, node_index) / comp["value"]