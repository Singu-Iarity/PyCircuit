def stamp(A, b, comp, node_index):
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