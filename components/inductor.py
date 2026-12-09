def stamp(A, b, comp, node_index, dt):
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