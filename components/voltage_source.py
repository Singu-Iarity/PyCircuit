import math
from components._shared import across, add_currents

TYPE = "V"
NONLINEAR = False

def source_value(comp, t, dt, sim_time):
    if comp["source"] == "DC":
        return comp["value"]
    args = comp["args"]
    if comp["source"] == "SIN":
        offset, amplitude, freq, phase = args
    elif comp["source"] == "SWEEP":
        v_min, v_max, f_min, f_max = args
        offset = (v_max + v_min) / 2
        amplitude = (v_max - v_min) / 2
        freq = f_min + (f_max - f_min) * t / sim_time
        phase = 0
    else:
        raise ValueError(f"Unknown source type '{comp['source']}' on {comp['name']}")
    comp["f_now"] = freq
    if t == 0:
        comp["angle_now"] = 0.0
    else:
        comp["angle_now"] = comp["angle_prev"] + 2 * math.pi * (comp["f_prev"] + freq) / 2 * dt
    return offset + amplitude * math.sin(comp["angle_now"] + math.radians(phase))

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    k = comp["index"]
    comp["v_now"] = source_value(comp, t, dt, sim_time)
    b[k] = comp["v_now"]
    node_1 = comp["nodes"][0]
    node_2 = comp["nodes"][1]
    ia = node_index.get(node_1)
    ib = node_index.get(node_2)
    if ia is not None:
        A[ia][k] += 1
        A[k][ia] += 1
    if ib is not None:
        A[ib][k] -= 1
        A[k][ib] -= 1

def current(comp, x, node_index, dt):
    return -x[comp["index"]]

def kcl(F, comp, x, node_index, dt):
    k = comp["index"]
    add_currents(F, comp, node_index, [x[k], -x[k]])
    F[k] = across(comp, x, node_index) - comp["v_now"]