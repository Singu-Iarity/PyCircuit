def voltage(node, x, node_index):
    if node == "0":
        return 0
    return x[node_index[node]]

def across(comp, x, node_index):
    return voltage(comp["nodes"][0], x, node_index) - voltage(comp["nodes"][1], x, node_index)