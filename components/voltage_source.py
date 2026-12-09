import math
from components._shared import across, add_currents
from ai_generated.units import parse_value
from parsing import split_args, read_expression

TYPE = "V"
BRANCH = True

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


def parse(name, spec, i):
    if "$" in spec and not ("(" in spec and not spec.startswith("{")):
        return {"value": 0.0, "expr": read_expression(spec, i), "source": "DC"}
    if "(" in spec:
        if not spec.endswith(")"):
            raise ValueError(f"Line {i + 1}: '{spec}' is missing a closing ')'")
        source = spec[:spec.index("(")].strip().upper()
        inside = spec[spec.index("(") + 1:-1]
        args = []
        arg_exprs = {}
        for part in split_args(inside):
            if "$" in part:
                arg_exprs[len(args)] = read_expression(part, i)     # worked out again every step
                args.append(0.0)
            else:
                args.append(parse_value(part))
        if source == "SIN" and len(args) not in [3, 4]:
            raise ValueError(f"Line {i + 1}: SIN needs (offset amplitude freq [phase])")
        if source == "SWEEP" and len(args) != 4:
            raise ValueError(f"Line {i + 1}: SWEEP needs (V_min V_max f_min f_max)")
        if source not in ["SIN", "SWEEP"]:
            raise ValueError(f"Line {i + 1}: unknown source type '{source}'")
        if len(args) == 3 and source == "SIN":
            args.append(0)
        comp = {"source": source, "args": args}
        if len(arg_exprs) > 0:
            comp["arg_exprs"] = arg_exprs
        return comp
    parts = spec.split()
    if len(parts) == 1:
        value = parts[0]
    elif parts[0].upper() == "DC":
        value = parts[1]
    else:
        raise ValueError(f"Line {i + 1}: can't read source spec '{spec}'")
    return {"value": parse_value(value), "source": "DC"}

def start(comp):
    comp["angle_prev"] = 0.0
    comp["f_prev"] = 0.0

def start_step(comp, x, node_index, h, settling):
    if "f_now" in comp:
        comp["f_prev"] = comp["f_now"]

def accept(comp, x, node_index, dt):
    if "angle_now" in comp:
        comp["angle_prev"] = comp["angle_now"]
        comp["f_prev"] = comp["f_now"]

def depends_on(comp, node_index):
    return [comp["index"]]