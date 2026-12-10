import numpy
from components._shared import across, add_currents
from parsing import read_positive

TYPE = "L"
POSITIVE = True

# An inductor on its own tracks its flux phi (so a changing value works, see FORMAT 6b). A coupled inductor
# (one named by a K line) tracks its current instead, since in a tightly coupled group each current is a
# small difference of big flux terms, which rounding would drown. Its current changes at the rate
# rate = sum over the group of gamma * v (see couple_up), so each step adds dt/2 * (rate_prev + rate_now).

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    if "group" in comp:
        stamp_coupled(A, b, comp, node_index, x, t, dt, sim_time)
        return
    stamp_rhs(b, comp, node_index, x, t, dt, sim_time)
    g = dt / (2 * comp["value"])
    ia = node_index.get(comp["nodes"][0])
    ib = node_index.get(comp["nodes"][1])
    if ia is not None:
        A[ia][ia] += g
    if ib is not None:
        A[ib][ib] += g
    if ia is not None and ib is not None:
        A[ia][ib] -= g
        A[ib][ia] -= g

def stamp_rhs(b, comp, node_index, x, t, dt, sim_time):
    if "group" in comp:
        i_eq = comp["i_prev"] + dt / 2 * comp["rate_prev"]
    else:
        i_eq = (comp["phi_prev"] + dt / 2 * comp["v_prev"]) / comp["value"]
    ia = node_index.get(comp["nodes"][0])
    ib = node_index.get(comp["nodes"][1])
    if ia is not None:
        b[ia] -= i_eq
    if ib is not None:
        b[ib] += i_eq

def stamp_coupled(A, b, comp, node_index, x, t, dt, sim_time):
    # i = i_prev + dt/2 * (rate_prev + sum of gamma * v): a fixed part, plus gamma * dt/2 for each
    # coupled inductor's voltage, so this inductor's row reaches every other winding's nodes
    stamp_rhs(b, comp, node_index, x, t, dt, sim_time)
    ia = node_index.get(comp["nodes"][0])
    ib = node_index.get(comp["nodes"][1])
    for other, gamma in zip(comp["group"], comp["gamma"]):
        g = gamma * dt / 2
        ja = node_index.get(other["nodes"][0])
        jb = node_index.get(other["nodes"][1])
        for row, sign in [(ia, 1), (ib, -1)]:
            if row is None:
                continue
            if ja is not None:
                A[row][ja] += sign * g
            if jb is not None:
                A[row][jb] -= sign * g

def rate(comp, x, node_index):
    # how fast a coupled inductor's current is changing: gamma times every coupled inductor's voltage
    total = 0.0
    for other, gamma in zip(comp["group"], comp["gamma"]):
        total += gamma * across(other, x, node_index)
    return total

def current(comp, x, node_index, dt):
    if dt is None:
        return comp["i_prev"]
    if "group" in comp:
        return comp["i_prev"] + dt / 2 * (comp["rate_prev"] + rate(comp, x, node_index))
    return (comp["phi_prev"] + dt / 2 * (across(comp, x, node_index) + comp["v_prev"])) / comp["value"]

def kcl(F, comp, x, node_index, dt):
    i = current(comp, x, node_index, dt)
    add_currents(F, comp, node_index, [i, -i])

def depends_on(comp, node_index):
    # a coupled inductor's current also depends on its partners' voltages
    rows = []
    for member in comp.get("group", [comp]):
        rows += [node_index[node] for node in member["nodes"] if node != "0"]
    return rows

def parse(name, spec, i):
    return read_positive(name, spec, i)

def couple_up(comp):
    # gamma: this inductor's row of the inverse of the group's inductance matrix. The group is every
    # inductor coupled to this one, directly or through others. Flux = matrix @ currents, so
    # currents = inverse @ flux, and d(current)/dt = inverse @ voltages.
    group = [comp]
    k = 0
    while k < len(group):
        for other, m, by in group[k]["mutual"]:
            if all(other is not member for member in group):
                group.append(other)
        k += 1
    where = {member["name"]: r for r, member in enumerate(group)}
    matrix = numpy.zeros((len(group), len(group)))
    couplings = []
    for r, member in enumerate(group):
        matrix[r][r] = member["value"]
        for other, m, by in member["mutual"]:
            matrix[r][where[other["name"]]] = m
            if all(by is not seen for seen in couplings):
                couplings.append(by)
    if numpy.linalg.eigvalsh(matrix).min() <= 0:
        lines = ", ".join(f"{by['name']} (line {by['line'] + 1})" for by in couplings)
        raise ValueError(f"the couplings {lines} can't all be true at once: no real set of windings has them. Lower some of the k values")
    comp["group"] = group
    comp["gamma"] = [float(value) for value in numpy.linalg.inv(matrix)[where[comp["name"]]]]

def start(comp):
    if "mutual" in comp:
        couple_up(comp)
        comp["rate_prev"] = 0.0
    comp["phi_prev"] = 0.0
    comp["i_prev"] = 0.0
    comp["v_prev"] = 0.0

def start_step(comp, x, node_index, h, settling):
    if "group" in comp:
        if settling:
            comp["i_prev"] = comp["i_prev"] + h * rate(comp, x, node_index)
        else:
            comp["rate_prev"] = rate(comp, x, node_index)
        return
    v = across(comp, x, node_index)
    if settling:
        comp["phi_prev"] = comp["phi_prev"] + h * v
        comp["i_prev"] = comp["phi_prev"] / comp["value"]
    else:
        comp["v_prev"] = v

def accept(comp, x, node_index, dt):
    if "group" in comp:
        rate_now = rate(comp, x, node_index)
        comp["i_prev"] = comp["i_prev"] + dt / 2 * (comp["rate_prev"] + rate_now)
        comp["rate_prev"] = rate_now
        return
    v_now = across(comp, x, node_index)
    comp["phi_prev"] = comp["phi_prev"] + dt / 2 * (v_now + comp["v_prev"])
    comp["i_prev"] = comp["phi_prev"] / comp["value"]
    comp["v_prev"] = v_now