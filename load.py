from ai_generated.units import parse_value
from matplotlib.colors import is_color_like
from variables import define, substitute, compile_expression
from components import BY_TYPE

def read_range(text, i):
    parts = [parse_value(v.strip()) for v in text.split(",")]
    if len(parts) != 2 or parts[0] >= parts[1]:
        raise ValueError(f"Line {i + 1}: a range needs two values, smallest first, like '-5, 5'")
    return parts

def read_instance(line, i):
    values = [v.strip() for v in line.split(",")]
    if len(values) < 3:
        raise ValueError(f"Line {i + 1}: '{line}' should be: name, node(s), subcircuit name")
    nodes = values[1:-1]
    for j in range(len(nodes)):
        if nodes[j] == "gnd":
            nodes[j] = "0"
    return {"name": values[0], "nodes": nodes, "subcircuit": values[-1], "line": i}

def expand(instance, subcircuits, path=()):
    name = instance["name"]
    sub_name = instance["subcircuit"]
    if sub_name not in subcircuits:
        raise ValueError(f"Line {instance['line'] + 1}: no subcircuit named '{sub_name}'")
    if sub_name in path:
        raise ValueError(f"Line {instance['line'] + 1}: subcircuit '{sub_name}' ends up inside itself ({' -> '.join(path + (sub_name,))}), which would never end")
    sub = subcircuits[sub_name]
    if len(instance["nodes"]) != len(sub["ports"]):
        raise ValueError(f"Line {instance['line'] + 1}: {sub_name} has {len(sub['ports'])} ports, but {name} connects {len(instance['nodes'])} nodes")
    port_map = {}
    for j in range(len(sub["ports"])):
        port_map[sub["ports"][j]] = instance["nodes"][j]

    def rename(node):
        if node == "0":
            return "0"
        if node in port_map:
            return port_map[node]
        return name + "." + node

    new_components = []
    for comp in sub["components"]:
        copy = dict(comp)
        copy["name"] = name + "." + comp["name"]
        copy["nodes"] = [rename(node) for node in comp["nodes"]]
        if "args" in copy:
            copy["args"] = list(copy["args"])
        new_components.append(copy)
    for inner in sub["instances"]:
        renamed = {"name": name + "." + inner["name"], "nodes": [rename(node) for node in inner["nodes"]],
                   "subcircuit": inner["subcircuit"], "line": inner["line"]}
        new_components.extend(expand(renamed, subcircuits, path + (sub_name,)))
    return new_components
def split_args(inside):
    parts = [""]
    depth = 0
    for char in inside:
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        if char.isspace() and depth == 0:
            if parts[-1] != "":
                parts.append("")
        else:
            parts[-1] += char
    if parts[-1] == "":
        parts.pop()
    return parts

def read_expression(text, i):
    if text.upper().startswith("DC "):
        text = text[3:].strip()
    if text.startswith("{") and text.endswith("}"):
        text = text[1:-1]
    return compile_expression(text, i)

def split_fields(line):
    fields = [""]
    depth = 0
    for char in line:
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        if char == "," and depth == 0:
            fields.append("")
        else:
            fields[-1] += char
    return [field.strip() for field in fields]

DIODE_DEFAULTS = (2.52e-9, 1.752)      # Is and n of a 1N4148, a common small diode

def parse_diode(name, nodes, spec, i):
    if "$" in spec:
        raise ValueError(f"Line {i + 1}: a diode's settings can't use signal variables")
    if "(" in spec:
        if not spec.endswith(")"):
            raise ValueError(f"Line {i + 1}: '{spec}' is missing a closing ')'")
        model = spec[:spec.index("(")].strip().upper()
        args = [parse_value(a) for a in split_args(spec[spec.index("(") + 1:-1])]
    else:
        model = spec.strip().upper()
        args = []
    Is, n = DIODE_DEFAULTS
    bv = None
    if model == "DIODE":
        if len(args) not in [0, 2]:
            raise ValueError(f"Line {i + 1}: DIODE takes no settings, or (Is n) like DIODE(1n 1.8)")
        if len(args) == 2:
            Is, n = args
    elif model == "ZENER":
        if len(args) not in [1, 3]:
            raise ValueError(f"Line {i + 1}: ZENER needs (breakdown voltage), or (breakdown Is n) like ZENER(5.1 1n 1.8)")
        bv = args[0]
        if len(args) == 3:
            Is, n = args[1], args[2]
        if bv <= 0:
            raise ValueError(f"Line {i + 1}: a ZENER's breakdown voltage must be greater than 0")
    else:
        raise ValueError(f"Line {i + 1}: '{spec}' isn't a diode type (DIODE or ZENER)")
    if Is <= 0 or n <= 0:
        raise ValueError(f"Line {i + 1}: a diode's Is and n must be greater than 0")
    return {"name": name, "type": "D", "nodes": nodes, "Is": Is, "n": n, "bv": bv, "ibv": 1e-3, "line": i}

MOSFET_DEFAULTS = {"NMOS": (2.0, 0.1), "PMOS": (-2.0, 0.1)}     # threshold (V) and K (A/V^2), roughly a 2N7000 / BS250

def parse_mosfet(name, nodes, spec, i):
    if "$" in spec:
        raise ValueError(f"Line {i + 1}: a MOSFET's settings can't use signal variables")
    if "(" in spec:
        if not spec.endswith(")"):
            raise ValueError(f"Line {i + 1}: '{spec}' is missing a closing ')'")
        model = spec[:spec.index("(")].strip().upper()
        args = [parse_value(a) for a in split_args(spec[spec.index("(") + 1:-1])]
    else:
        model = spec.strip().upper()
        args = []
    if model not in MOSFET_DEFAULTS:
        raise ValueError(f"Line {i + 1}: '{spec}' isn't a MOSFET type (NMOS or PMOS)")
    if len(args) == 0:
        vth, k = MOSFET_DEFAULTS[model]
        lam = 0.0
    elif len(args) in [2, 3]:
        vth, k = args[0], args[1]
        lam = args[2] if len(args) == 3 else 0.0
    else:
        raise ValueError(f"Line {i + 1}: {model} takes no settings, or (threshold K) or (threshold K lambda), like {model}({'-' if model == 'PMOS' else ''}2 1m)")
    if k <= 0 or lam < 0:
        raise ValueError(f"Line {i + 1}: a MOSFET's K must be greater than 0, and lambda can't be negative")
    sign = 1 if model == "NMOS" else -1
    # a PMOS is worked out as an NMOS with every voltage flipped, so its threshold is flipped too
    return {"name": name, "type": "M", "nodes": nodes, "sign": sign, "vth": sign * vth, "k": k, "lambda": lam, "line": i}

BJT_DEFAULTS = (100.0, 1e-14)      # beta and Is of a typical small transistor

def parse_bjt(name, nodes, spec, i):
    if "$" in spec:
        raise ValueError(f"Line {i + 1}: a transistor's settings can't use signal variables")
    if "(" in spec:
        if not spec.endswith(")"):
            raise ValueError(f"Line {i + 1}: '{spec}' is missing a closing ')'")
        model = spec[:spec.index("(")].strip().upper()
        args = [parse_value(a) for a in split_args(spec[spec.index("(") + 1:-1])]
    else:
        model = spec.strip().upper()
        args = []
    if model not in ["NPN", "PNP"]:
        raise ValueError(f"Line {i + 1}: '{spec}' isn't a transistor type (NPN or PNP)")
    if len(args) > 3:
        raise ValueError(f"Line {i + 1}: {model} takes up to 3 settings, (beta Is Early_voltage), like {model}(200 10f 100)")
    beta, Is = BJT_DEFAULTS
    va = None
    if len(args) >= 1:
        beta = args[0]
    if len(args) >= 2:
        Is = args[1]
    if len(args) == 3:
        va = args[2]
    if beta <= 0 or Is <= 0 or (va is not None and va <= 0):
        raise ValueError(f"Line {i + 1}: a transistor's beta, Is and Early voltage must be greater than 0")
    sign = 1 if model == "NPN" else -1
    return {"name": name, "type": "Q", "nodes": nodes, "sign": sign, "beta": beta, "beta_r": 1.0, "Is": Is, "va": va, "line": i}

def parse_component(line, i):
    values = split_fields(line)
    name = values[0]
    component_type = values[0][0].upper()
    if component_type not in BY_TYPE:
        raise ValueError(f"Line {i + 1}: '{name}' starts with '{component_type}', which isn't a component type ({', '.join(BY_TYPE)}, or X for a subcircuit)")
    if component_type == "M":
        if len(values) != 5:
            raise ValueError(f"Line {i + 1}: '{line}' should have 5 fields: name, drain, gate, source, NMOS(...) or PMOS(...)")
    elif component_type == "Q":
        if len(values) != 5:
            raise ValueError(f"Line {i + 1}: '{line}' should have 5 fields: name, collector, base, emitter, NPN(...) or PNP(...)")
    elif len(values) != 4:
        raise ValueError(f"Line {i + 1}: '{line}' should have 4 fields: name, node+, node-, value")
    nodes = values[1:-1]
    for j in range(len(nodes)):
        if nodes[j] == "gnd":
            nodes[j] = "0"
    if component_type == "D":
        return parse_diode(name, nodes, values[-1], i)
    if component_type == "M":
        return parse_mosfet(name, nodes, values[-1], i)
    if component_type == "Q":
        return parse_bjt(name, nodes, values[-1], i)
    if "$" in values[3] and not ("(" in values[3] and not values[3].startswith("{")):
        comp = {"name": name, "type": component_type, "nodes": nodes, "value": 0.0, "expr": read_expression(values[3], i), "line": i}
        if component_type in ["V", "I"]:
            comp["source"] = "DC"
        return comp
    if component_type in ["V", "I"]:
        spec = values[3]
        if "(" in spec:
            if not spec.endswith(")"):
                raise ValueError(f"Line {i + 1}: '{line}' is missing a closing ')'")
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
            comp = {"name": name, "type": component_type, "nodes": nodes, "source": source, "args": args, "line": i}
            if len(arg_exprs) > 0:
                comp["arg_exprs"] = arg_exprs
        else:
            parts = spec.split()
            if len(parts) == 1:
                value = parts[0]
            elif parts[0].upper() == "DC":
                value = parts[1]
            else:
                raise ValueError(f"Line {i + 1}: can't read source spec '{spec}'")
            comp = {"name": name, "type": component_type, "nodes": nodes, "value": parse_value(value), "source": "DC"}
    else:
        value = parse_value(values[3])
        if value <= 0:
            raise ValueError(f"Line {i + 1}: {name} needs a value greater than 0")
        comp = {"name": name, "type": component_type, "nodes": nodes, "value": value}
    return comp

def check_form(output, nodes, names, signals, text):
    if output[0].startswith("$"):
        if len(output) != 1 or output[0][1:] not in signals:
            raise ValueError(f"'{text}': {output[0]} isn't a signal variable (one defined like '$V = voltage, out')")
        return
    if output[0] == "frequency":
        if len(output) < 2:
            raise ValueError(f"'{text}' should be 'frequency, voltage, node' or 'frequency, current, component'")
        check_form(output[1:], nodes, names, signals, text)
        return
    if output[0] == "voltage":
        if len(output) not in [2, 3]:
            raise ValueError(f"'{text}' should be 'voltage, node' or 'voltage, node+, node-'")
        for j in range(1, len(output)):
            if output[j] == "gnd":
                output[j] = "0"
            elif output[j] not in nodes:
                raise ValueError(f"'{text}' uses node '{output[j]}', which nothing is connected to")
    elif output[0] == "current":
        if len(output) != 2:
            raise ValueError(f"'{text}' should be 'current, component name'")
        if output[1] not in names:
            raise ValueError(f"'{text}' names '{output[1]}', but there is no component with that name")
    else:
        raise ValueError(f"'{text}' should start with voltage, current or frequency (check your @output and @check lines)")

def validate(components, settings):
    if len(components) == 0:
        raise ValueError("there are no components; add a #circuit block with at least one component")
    for setting in ["time_step", "sim_time", "output_type"]:
        if setting not in settings:
            raise ValueError(f"missing the @{setting} setting in the #sim block")
    if settings["output_type"] not in ["plot", "value", "both"]:
        raise ValueError(f"@output_type must be plot, value or both, not '{settings['output_type']}'")
    if settings["time_step"] == "auto":
        if settings["sim_time"] != "auto" and settings["sim_time"] <= 0:
            raise ValueError("@sim_time must be greater than 0")
    elif settings["time_step"] <= 0 or (settings["sim_time"] != "auto" and settings["sim_time"] < settings["time_step"]):
        raise ValueError("@time_step must be greater than 0, and @sim_time at least as long as @time_step")
    if "accuracy" in settings and not 0 < settings["accuracy"] < 1:
        raise ValueError("@accuracy must be between 0 and 1, for example 1e-6")
    if "max_step" in settings:
        if settings["time_step"] != "auto":
            raise ValueError("@max_step only works with @time_step: auto")
        if settings["max_step"] <= 0:
            raise ValueError("@max_step must be greater than 0")
    if "outputs" not in settings or len(settings["outputs"]) == 0:
        raise ValueError("there are no @output lines in the #sim block")

    names = []
    nodes = []
    for comp in components:
        if comp["name"] in names:
            raise ValueError(f"two components are named '{comp['name']}'")
        names.append(comp["name"])
        for node in comp["nodes"]:
            if node not in nodes:
                nodes.append(node)
    if "0" not in nodes:
        raise ValueError("nothing is connected to ground (node 0 or gnd)")

    signals = settings["signals"]
    for name in signals:
        if "form" in signals[name]:
            form = signals[name]["form"]
            check_form(form, nodes, names, signals, f"${name} = " + ", ".join(form))
    for output in settings["outputs"]:
        check_form(output, nodes, names, signals, ", ".join(output))

def new_check(form, i):
    return {"form": form, "at": None, "tolerance": 0.01, "relative": True, "line": i}

def resolve_checks(expect, settings):
    if expect is None or "outputs" not in settings:
        return
    for check in expect["checks"]:
        if check["form"] is None:
            check["output"] = 0
        elif check["form"] in settings["outputs"]:
            check["output"] = settings["outputs"].index(check["form"])
        else:
            settings["outputs"].append(check["form"])
            check["output"] = len(settings["outputs"]) - 1

def check_tolerance(check):
    tolerance = check["tolerance"]
    value = check["value"]
    if check["relative"]:
        percent = tolerance * 100
        text = f"{percent:g}%"
    elif value != 0:
        percent = tolerance / abs(value) * 100
        text = f"{tolerance:g} (that's {percent:.0f}% of the expected {value:g})"
    else:
        return None
    if percent > 25:
        hint = ""
        if not check["relative"] and tolerance >= 1:
            hint = f" If you meant {tolerance:g}%, add the % sign."
        return f"@tolerance is {text}, which is very loose, so the check will pass almost anything.{hint}"
    return None

def validate_checks(expect, settings):
    settings["check_times"] = []
    if expect is None:
        return
    for check in expect["checks"]:
        where = f"Line {check['line'] + 1}"
        if "value" not in check:
            raise ValueError(f"{where}: this check has no @value")
        if check["tolerance"] < 0:
            raise ValueError(f"{where}: @tolerance can't be negative")
        if check["at"] is not None:
            latest = settings["sim_time"]
            if latest == "auto":
                latest = float("inf")       # the run carries on at least until the last @at
            if settings["time_step"] == "auto":
                if check["at"] <= 0 or check["at"] > latest:
                    raise ValueError(f"{where}: @at must be after 0 and no later than @sim_time")
            elif check["at"] < settings["time_step"] or check["at"] > latest:
                raise ValueError(f"{where}: @at must be between @time_step and @sim_time")
            settings["check_times"].append(check["at"])     # with @time_step: auto, the solver lands exactly on these
        warning = check_tolerance(check)
        if warning is not None:
            check["warning"] = warning

def signal_allowed(line, current_block):
    if line.startswith("@"):
        return line.split(":")[0].strip() in ["@output", "@y_axis", "@x_axis", "@check"]
    return current_block in ["circuit", "subcircuit"] and not line.startswith("#")

def parse_lines(lines: list, final=True):
    expect = None
    components = []
    settings = {}
    current_block = None
    current_plot = None
    last_output = None
    subcircuits = {}
    instances = []
    current_sub = None
    variables = {}
    settings["signals"] = {"t": {"time": True}}     # $t is built in: the time, in seconds
    for i in range(len(lines)):
        line = lines[i].strip()
        if line == "" or line.startswith("*"):
            continue
        if line.startswith("$"):
            define(line, variables, settings["signals"], i)
            continue
        line = substitute(line, variables, settings["signals"], i)
        if "$" in line and not signal_allowed(line, current_block):
            raise ValueError(f"Line {i + 1}: signal variables change during the simulation, so they can only be used in component values, @output, @y_axis, @x_axis and @check")
        if line.startswith("@") and ":" not in line:
            raise ValueError(f"Line {i + 1}: settings are written '@name: value', with a colon")    
        if line.startswith("#"):
            header = line[1:].split(" ", 1)     # "#subcircuit LOWPASS, in, out" -> ["subcircuit", "LOWPASS, in, out"]
            current_block = header[0].lower()
            if current_block == "subcircuit":
                if len(header) < 2:
                    raise ValueError(f"Line {i + 1}: #subcircuit needs a name and ports, like '#subcircuit LOWPASS, in, out'")
                fields = [v.strip() for v in header[1].split(",")]
                if len(fields) < 2:
                    raise ValueError(f"Line {i + 1}: subcircuit '{fields[0]}' needs at least one port")
                if fields[0] in subcircuits:
                    raise ValueError(f"Line {i + 1}: subcircuit '{fields[0]}' is defined twice")
                if "0" in fields[1:] or "gnd" in fields[1:]:
                    raise ValueError(f"Line {i + 1}: ground can't be a port, it is already shared")
                current_sub = fields[0]
                subcircuits[current_sub] = {"ports": fields[1:], "components": [], "instances": []}
            continue
        if current_block == "circuit":
            if line[0].upper() == "X":
                instances.append(read_instance(line, i))
            else:
                components.append(parse_component(line, i))
        elif current_block == "subcircuit":
            if line[0].upper() == "X":
                subcircuits[current_sub]["instances"].append(read_instance(line, i))
            else:
                subcircuits[current_sub]["components"].append(parse_component(line, i))
        elif current_block == "sim":
            if line.startswith("@"):
                line_list = [l.strip() for l in line.split(":", 1)]
                sim_var = line_list[0][1:]
                if sim_var == "y_axis":
                    sim_var = "output"
                if sim_var in ["time_step", "sim_time"] and line_list[1].lower() == "auto":
                    settings[sim_var] = "auto"
                elif sim_var in ["time_step", "sim_time", "max_value", "accuracy", "max_step"]:
                    settings[sim_var] = parse_value(line_list[1])
                elif sim_var == "x_axis":
                    if current_plot is None:
                        raise ValueError(f"Line {i + 1}: @x_axis must come after a @plot line")
                    settings["outputs"].append([v.strip() for v in line_list[1].split(",")])
                    current_plot["x"] = len(settings["outputs"]) - 1
                elif sim_var == "output":
                    if "outputs" not in settings:
                        settings["outputs"] = []
                        settings["plots"] = []
                    settings["outputs"].append([v.strip() for v in line_list[1].split(",")])
                    index = len(settings["outputs"]) - 1
                    last_output = index
                    if current_plot is None:
                        settings["plots"].append({"title": None, "outputs": [index]})  # its own graph, like before
                    else:
                        current_plot["outputs"].append(index)
                elif sim_var == "plot":
                    if "outputs" not in settings:
                        settings["outputs"] = []
                        settings["plots"] = []
                    current_plot = {"title": line_list[1], "outputs": []}
                    settings["plots"].append(current_plot)
                elif sim_var in ["ylabel", "ylim"]:
                    if current_plot is None:
                        raise ValueError(f"Line {i + 1}: @{sim_var} must come after a @plot line")
                    if sim_var == "ylabel":
                        current_plot["ylabel"] = line_list[1]
                    else:
                        current_plot["ylim"] = read_range(line_list[1], i)
                elif sim_var == "xlim":
                    settings["xlim"] = read_range(line_list[1], i)
                elif sim_var == "color":
                    if last_output is None:
                        raise ValueError(f"Line {i + 1}: @color must come after an @output line")
                    if not is_color_like(line_list[1]):
                        raise ValueError(f"Line {i + 1}: '{line_list[1]}' is not a colour matplotlib knows")
                    if "colors" not in settings:
                        settings["colors"] = {}
                    settings["colors"][last_output] = line_list[1]
                else:
                    settings[sim_var] = line_list[1]
        elif current_block == "expect":
            if expect is None:
                expect = {"checks": []}
            if line.startswith("@"):
                line_list = [l.strip() for l in line.split(":", 1)]
                expect_value = line_list[0][1:]
                if expect_value == "check":
                    expect["checks"].append(new_check([v.strip() for v in line_list[1].split(",")], i))
                    continue
                if len(expect["checks"]) == 0:
                    expect["checks"].append(new_check(None, i))     # old style, no @check: use the first @output
                check = expect["checks"][-1]                        # @value, @at, @tolerance go with the latest @check
                if expect_value == "value":
                    check["value"] = parse_value(line_list[1])
                elif expect_value == "at":
                    check["at"] = parse_value(line_list[1])
                elif expect_value == "tolerance":
                    if "%" in line_list[1]:
                        symbol_index = line_list[1].index("%")
                        check["tolerance"] = parse_value(line_list[1][0:symbol_index]) / 100
                        check["relative"] = True
                    else:
                        check["tolerance"] = parse_value(line_list[1])
                        check["relative"] = False
                else:
                    raise ValueError(f"Line {i + 1}: unknown #expect setting '@{expect_value}'")
        else:
            raise ValueError(f"Line {i + 1}: '{line}' is not inside a #circuit, #subcircuit, #sim, or #expect block")
    if final:
        for instance in instances:
            components.extend(expand(instance, subcircuits))
        resolve_checks(expect, settings)
        validate(components, settings)
        validate_checks(expect, settings)
    return components, settings, expect


if __name__ == "__main__":
    with open("tests/test_case.pycir") as file:
        components, settings, expect = parse_lines(file.readlines())
    for comp in components:
        print(comp)
    print(settings)
