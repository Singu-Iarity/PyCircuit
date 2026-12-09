from components import resistor, capacitor, inductor, voltage_source, current_source
from output import format_value
import numpy
from frequency import frequency_series

def build_index(components):
    result = {}
    index = 0
    for i in range(len(components)):
        nodes = components[i]["nodes"]
        for j in range(len(nodes)):
            if nodes[j] == "0":
                continue
            if nodes[j] not in result:
                result[nodes[j]] = index
                index += 1
    return result

def index_sources(components, node_index):
    next_number = len(node_index)

    for i in range(len(components)):
        if components[i]["type"] == "V":
            components[i]["index"] = next_number
            next_number += 1
    return next_number

def build_matrix(components, node_index, N, dt, t, sim_time):
    # A = [[0] * N for _ in range(N)]
    A = numpy.zeros((N, N)) # This uses numpy to acheive the same result as the line above, but at a 2-5x faster rate. comment this line and uncomment the one above to return back to the original matrix creation
    b = [0] * N
    for i in range(len(components)):
        if components[i]["type"] == "R":
            resistor.stamp(A, b, components[i], node_index)
        elif components[i]["type"] == "V":
            voltage_source.stamp(A, b, components[i], node_index, t, sim_time)
        elif components[i]["type"] == "C":
            capacitor.stamp(A, b, components[i], node_index, dt)
        elif components[i]["type"] == "L":
            inductor.stamp(A, b, components[i], node_index, dt)
        elif components[i]["type"] == "I":
            current_source.stamp(A, b, components[i], node_index, t, sim_time)
    return A, b

def initial_state(components, node_index, N, dt, sim_time):
    for settling in [True, False]:
        if settling:
            h = dt * 1e-6
        else:
            h = dt * 1e-3
        A, b = build_matrix(components, node_index, N, 2 * h, 0, sim_time)
        x = solve(A, b)
        for comp in components:
            v = voltage(comp["nodes"][0], x, node_index) - voltage(comp["nodes"][1], x, node_index)
            if comp["type"] == "C":
                if settling:
                    comp["q_prev"] = comp["value"] * v
                else:
                    comp["i_prev"] = (comp["value"] * v - comp["q_prev"]) / h
            elif comp["type"] == "L":
                if settling:
                    comp["phi_prev"] = comp["phi_prev"] + h * v
                    comp["i_prev"] = comp["phi_prev"] / comp["value"]
                else:
                    comp["v_prev"] = v

def solve(A, b):
    return [float(v) for v in numpy.linalg.solve(A, b)]

def run_sim(components, settings):
    values = []
    dt = settings["time_step"]
    steps = round(settings["sim_time"] / dt)
    if steps < 1:
        raise ValueError(f"sim_time ({settings['sim_time']:g} s) must be longer than time_step {format_value(dt, "s")} ({dt:.3g} s)")
    times = []
    for i in range(len(settings["outputs"])):
        values.append([])
    node_index = build_index(components)
    N = index_sources(components, node_index)
    for i in range(len(components)):
        if components[i]["type"] == "C":
            components[i]["q_prev"] = 0.0
            components[i]["i_prev"] = 0.0
        elif components[i]["type"] == "L":
            components[i]["phi_prev"] = 0.0
            components[i]["i_prev"] = 0.0
            components[i]["v_prev"] = 0.0
    initial_state(components, node_index, N, dt, settings["sim_time"])
    for step in range(1, steps + 1):
        t = step * dt
        A, b = build_matrix(components, node_index, N, dt, t, settings["sim_time"])
        x = solve(A, b)
        for i in range(len(components)):
            node_1_voltage = voltage(components[i]["nodes"][0], x, node_index)
            node_2_voltage = voltage(components[i]["nodes"][1], x, node_index)
            if components[i]["type"] == "C":
                v_now = node_1_voltage - node_2_voltage
                q_now = components[i]["value"] * v_now
                components[i]["i_prev"] = 2 * (q_now - components[i]["q_prev"]) / dt - components[i]["i_prev"]
                components[i]["q_prev"] = q_now
            elif components[i]["type"] == "L":
                v_now = node_1_voltage - node_2_voltage
                components[i]["phi_prev"] = components[i]["phi_prev"] + dt / 2 * (v_now + components[i]["v_prev"])
                components[i]["i_prev"] = components[i]["phi_prev"] / components[i]["value"]
                components[i]["v_prev"] = v_now
        times.append(t)
        for i in range(len(settings["outputs"])):
            output = settings["outputs"][i]
            if output[0] == "frequency":
                output = output[1:]
            values[i].append(get_output(output, components, x, node_index))
    for i in range(len(settings["outputs"])):
        if settings["outputs"][i][0] == "frequency":
            values[i] = frequency_series(times, values[i])
    return times, values
#    results = []
#    for i in range(len(settings["outputs"])):
#        results.append(get_output(settings["outputs"][i], components, x, node_index))
#    return results

def voltage(node, x, node_index):
    if node == "0":
        return 0
    else:
        return x[node_index[node]]

def get_output(output, components, x, node_index):
    output_type = output[0]
    if output_type == "voltage":
        if len(output) == 2:
            return voltage(output[1], x, node_index)
        else:
            return voltage(output[1], x, node_index) - voltage(output[2], x, node_index) 
    elif output_type == "current":
        comp = None
        for i in range(len(components)):
            if components[i]["name"] == output[1]:
                comp = components[i]
        if comp is None:
            raise ValueError(f"No component named '{output[1]}'")
        if comp["type"] == "R":
            va = voltage(comp["nodes"][0], x, node_index)
            vb = voltage(comp["nodes"][1], x, node_index)
            return (va - vb) / comp["value"]
        if comp["type"] == "V":
            return -x[comp["index"]]
        if comp["type"] == "L":
            return comp["i_prev"]
        if comp["type"] == "C":
            return comp["i_prev"]
        if comp["type"] == "I":
            return comp["i_now"]
        else:
            raise ValueError(f"No component of type '{comp['type']}'")
    else:
        raise ValueError(f"No output type '{output_type}'")