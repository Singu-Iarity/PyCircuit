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