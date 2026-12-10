def voltage(node, x, node_index):
    if node == "0":
        return 0
    return x[node_index[node]]

def across(comp, x, node_index):
    return voltage(comp["nodes"][0], x, node_index) - voltage(comp["nodes"][1], x, node_index)

def add_currents(F, comp, node_index, currents):
    for node, i in zip(comp["nodes"], currents):
        row = node_index.get(node)
        if row is not None:
            F[row] += i

def nothing(*args):
    pass

def node_rows(comp, node_index):
    return [node_index[node] for node in comp["nodes"] if node != "0"]

DEFAULTS = {
    "NODES": ["node+", "node-"],    # the node fields on its line, in order
    "VALUE": "value",               # what its last field is called in error messages
    "NONLINEAR": False,             # True: solved with Newton every step
    "LINKS": False,                 # True: its fields name other components instead of nodes (a coupling)
    "BRANCH": False,                # True: its current is an extra unknown (voltage sources)
    "POSITIVE": False,              # True: its value must stay above 0
    "link": nothing,                # link(comp, by_name): find the components it names, once everything is loaded
    "start": nothing,               # start(comp): set up its state before the run
    "start_step": nothing,          # start_step(comp, x, node_index, h, settling): after each tiny start-up step
    "accept": nothing,              # accept(comp, x, node_index, dt): after each accepted step
    "depends_on": node_rows,        # depends_on(comp, node_index): the unknowns its current depends on
    "stamp_rhs": None,              # stamp_rhs(b, comp, node_index, x, t, dt, sim_time): only its part of b, for
                                    # reusing the matrix; None means "not written", so the matrix is rebuilt every step
}