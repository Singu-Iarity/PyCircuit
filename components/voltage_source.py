from components._shared import across, add_currents
from ai_generated.units import parse_value
from parsing import split_args, read_expression
from sources import BY_NAME

TYPE = "V"
BRANCH = True

def source_value(comp, t, dt, sim_time):
    return BY_NAME[comp["source"]].value(comp, t, dt, sim_time)

def stamp(A, b, comp, node_index, x, t, dt, sim_time):
    stamp_rhs(b, comp, node_index, x, t, dt, sim_time)
    k = comp["index"]
    ia = node_index.get(comp["nodes"][0])
    ib = node_index.get(comp["nodes"][1])
    if ia is not None:
        A[ia][k] += 1
        A[k][ia] += 1
    if ib is not None:
        A[ib][k] -= 1
        A[k][ib] -= 1

def stamp_rhs(b, comp, node_index, x, t, dt, sim_time):
    comp["v_now"] = source_value(comp, t, dt, sim_time)
    b[comp["index"]] = comp["v_now"]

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
                args.append(None)
            else:
                args.append(parse_value(part))
        if source not in BY_NAME:
            raise ValueError(f"Line {i + 1}: unknown source type '{source}'")
        BY_NAME[source].check(args, i)      # the right number of settings, with any optional ones filled in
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
    BY_NAME[comp["source"]].start(comp)

def start_step(comp, x, node_index, h, settling):
    BY_NAME[comp["source"]].start_step(comp)

def accept(comp, x, node_index, dt):
    BY_NAME[comp["source"]].accept(comp)

def depends_on(comp, node_index):
    return [comp["index"]]