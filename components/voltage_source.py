import math

def source_value(comp, t, sim_time):
    if comp["source"] == "DC":
        return comp["value"]
    args = comp["args"]
    if comp["source"] == "SIN":
        offset, amplitude, freq, phase = args
        return offset + amplitude * math.sin(2 * math.pi * freq * t + math.radians(phase))
    if comp["source"] == "SWEEP":
        v_min, v_max, f_min, f_max = args
        offset = (v_max + v_min) / 2
        amplitude = (v_max - v_min) / 2
        angle = 2 * math.pi * (f_min * t + (f_max - f_min) * t**2 / (2 * sim_time))
        return offset + amplitude * math.sin(angle)
    raise ValueError(f"Unknown source type '{comp['source']}' on {comp['name']}")

def stamp(A, b, comp, node_index, t, sim_time):
    k = comp["index"]
    b[k] = source_value(comp, t, sim_time)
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