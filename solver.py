from components import resistor, capacitor, inductor, diode, mosfet, voltage_source, current_source
from output import format_value
import numpy
import math
from fractions import Fraction
from frequency import frequency_series
from variables import run_expression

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

def build_matrix(components, node_index, N, dt, t, sim_time, x=None):
    # A = [[0] * N for _ in range(N)]
    A = numpy.zeros((N, N)) # This uses numpy to acheive the same result as the line above, but at a 2-5x faster rate. comment this line and uncomment the one above to return back to the original matrix creation
    b = [0] * N
    for i in range(len(components)):
        if components[i]["type"] == "R":
            resistor.stamp(A, b, components[i], node_index)
        elif components[i]["type"] == "V":
            voltage_source.stamp(A, b, components[i], node_index, t, dt, sim_time)
        elif components[i]["type"] == "C":
            capacitor.stamp(A, b, components[i], node_index, dt)
        elif components[i]["type"] == "L":
            inductor.stamp(A, b, components[i], node_index, dt)
        elif components[i]["type"] == "I":
            current_source.stamp(A, b, components[i], node_index, t, dt, sim_time)
        elif components[i]["type"] == "D":
            diode.stamp(A, b, components[i], node_index, x)
        elif components[i]["type"] == "M":
            mosfet.stamp(A, b, components[i], node_index, x)
    return A, b

def initial_state(components, signals, controls, node_index, N, dt, sim_time):
    x = [0.0] * N
    for settling in [True, False]:
        if settling:
            h = dt * 1e-6
        else:
            h = dt * 1e-3
        x = solve_step(components, signals, controls, node_index, N, x, 2 * h, 0, sim_time)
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
            elif "f_now" in comp:
                comp["f_prev"] = comp["f_now"]
    return x

def compute_signals(signals, components, x, node_index, t, dt=None):
    signal_now = {}
    for name in signals:
        if "time" in signals[name]:
            signal_now[name] = t
        elif "form" in signals[name]:
            signal_now[name] = get_output(signals[name]["form"], components, x, node_index, dt)
        else:
            try:
                signal_now[name] = run_expression(signals[name]["code"], signal_now)
            except Exception as error:
                raise ValueError(f"at {format_value(t, 's')}, ${name} (line {signals[name]['line'] + 1}) couldn't be worked out ({error})")
    return signal_now

def update_values(components, signal_now, t):
    for comp in components:
        if "expr" in comp:
            try:
                value = run_expression(comp["expr"], signal_now)
            except Exception as error:
                raise ValueError(f"at {format_value(t, 's')}, {comp['name']}'s value (line {comp['line'] + 1}) couldn't be worked out ({error})")
            if comp["type"] in ["R", "C", "L"] and not value > 0:
                raise ValueError(f"at {format_value(t, 's')}, {comp['name']}'s value became {value:g}, but it has to stay above 0")
            comp["value"] = value
        if "arg_exprs" in comp:
            for k in comp["arg_exprs"]:
                try:
                    comp["args"][k] = run_expression(comp["arg_exprs"][k], signal_now)
                except Exception as error:
                    raise ValueError(f"at {format_value(t, 's')}, {comp['name']}'s source (line {comp['line'] + 1}) couldn't be worked out ({error})")

def solve(A, b):
    return [float(v) for v in numpy.linalg.solve(A, b)]
class NoConvergence(Exception):
    pass

class SimulationStopped(Exception):
    pass

MAX_ITERATIONS = 50     # Newton passes per step before giving up on that step size
MAX_HALVINGS = 10       # a step can be split down to 1/1024 of @time_step

def find_controls(signals, components, node_index):
    controls = []
    for name in signals:
        if "form" not in signals[name]:
            continue
        form = signals[name]["form"]
        if form[0] == "voltage":
            nodes = form[1:]
        else:
            comp = next(c for c in components if c["name"] == form[1])
            if comp["type"] == "V":
                controls.append(comp["index"])
            nodes = comp["nodes"] if comp["type"] in ["R", "C", "L", "D", "M"] else []
        for node in nodes:
            if node != "0":
                controls.append(node_index[node])
    return sorted(set(controls))

def residual(components, signals, node_index, N, x, dt, t, sim_time):
    signal_now = compute_signals(signals, components, x, node_index, t, dt)
    update_values(components, signal_now, t)
    A, b = build_matrix(components, node_index, N, dt, t, sim_time, x)
    return A, A @ x - numpy.array(b), signal_now

def newton_solve(components, signals, controls, node_index, N, x_guess, dt, t, sim_time):
    x = numpy.array(x_guess, dtype=float)
    A, F, signal_now = residual(components, signals, node_index, N, x, dt, t, sim_time)
    for iteration in range(MAX_ITERATIONS):
        J = A.copy()
        for j in controls:
            nudge = 1e-7 * (abs(x[j]) + 1e-3)
            x_nudged = x.copy()
            x_nudged[j] += nudge
            F_nudged = residual(components, signals, node_index, N, x_nudged, dt, t, sim_time)[1]
            J[:, j] = (F_nudged - F) / nudge
        dx = numpy.linalg.solve(J, -F)
        full_step = True
        for attempt in range(30):
            try:
                A, F, signal_now = residual(components, signals, node_index, N, x + dx, dt, t, sim_time)
                break
            except ValueError:
                dx = dx / 2         # that jump made a value invalid, so try a shorter one
                full_step = False
        else:
            raise NoConvergence("every guess made a component value go to 0 or below")
        x = x + dx
        if full_step and numpy.all(numpy.abs(dx) <= 1e-9 * numpy.abs(x) + 1e-12):
            return [float(v) for v in x]
    raise NoConvergence(f"the feedback didn't settle within {MAX_ITERATIONS} passes")

def solve_step(components, signals, controls, node_index, N, x_guess, dt, t, sim_time):
    if controls is None:        # no $ component values: one plain solve, exactly as before
        A, b = build_matrix(components, node_index, N, dt, t, sim_time)
        return solve(A, b)
    return newton_solve(components, signals, controls, node_index, N, x_guess, dt, t, sim_time)

def update_states(components, x, node_index, dt):
    for comp in components:
        v_now = voltage(comp["nodes"][0], x, node_index) - voltage(comp["nodes"][1], x, node_index)
        if comp["type"] == "C":
            q_now = comp["value"] * v_now
            comp["i_prev"] = 2 * (q_now - comp["q_prev"]) / dt - comp["i_prev"]
            comp["q_prev"] = q_now
        elif comp["type"] == "L":
            comp["phi_prev"] = comp["phi_prev"] + dt / 2 * (v_now + comp["v_prev"])
            comp["i_prev"] = comp["phi_prev"] / comp["value"]
            comp["v_prev"] = v_now
        elif "angle_now" in comp:
            comp["angle_prev"] = comp["angle_now"]
            comp["f_prev"] = comp["f_now"]

def advance(components, signals, controls, node_index, N, x_prev, dt, t, sim_time, depth=0):
    # one step from t - dt to t; if it fails, try it as two half steps instead
    try:
        x = solve_step(components, signals, controls, node_index, N, x_prev, dt, t, sim_time)
    except (NoConvergence, ValueError, numpy.linalg.LinAlgError) as error:
        if depth == MAX_HALVINGS:
            raise SimulationStopped(f"{error}, even with a step {2 ** depth} times smaller")
        x = advance(components, signals, controls, node_index, N, x_prev, dt / 2, t - dt / 2, sim_time, depth + 1)
        return advance(components, signals, controls, node_index, N, x, dt / 2, t, sim_time, depth + 1)
    update_states(components, x, node_index, dt)
    return x

DEFAULT_ACCURACY = 1e-6     # @accuracy: the error each step may add, as a fraction of that value's size
MAX_GROWTH = 2              # a step can be at most twice as long as the one before
MIN_POINTS = 100            # without @max_step, steps are never longer than sim_time / 100, so plots stay smooth

def predict(history, t_new):
    # extends a parabola through the last three accepted points (t, x) out to t_new
    (t0, x0), (t1, x1), (t2, x2) = history
    slope_01 = (x1 - x0) / (t1 - t0)
    slope_12 = (x2 - x1) / (t2 - t1)
    bend = (slope_12 - slope_01) / (t2 - t0)
    return x2 + slope_12 * (t_new - t2) + bend * (t_new - t2) * (t_new - t1)

def error_ratio(x, x_guess, history, t_new, scale, accuracy):
    # the step's estimated error divided by the error allowed, so 1 or less means keep it
    t0, t1, t2 = history[0][0], history[1][0], history[2][0]
    h = t_new - t2
    spread = (t_new - t0) * (t_new - t1) * (t_new - t2)
    share = (h ** 3 / 12) / (h ** 3 / 12 + spread / 6)      # how much of the gap is the solver's own error
    error = numpy.abs(x - x_guess) * share
    allowed = accuracy * scale + 1e-12
    return float(numpy.max(error / allowed))

def find_runaway(x, signal_now, components, node_index, limit):
    # returns a message if anything is nan, infinite, or bigger than limit, otherwise None
    names = {}
    for node in node_index:
        names[node_index[node]] = f"V({node})"
    for comp in components:
        if comp["type"] == "V":
            names[comp["index"]] = f"I({comp['name']})"
    for k in range(len(x)):
        if not abs(x[k]) <= limit:
            return f"{names[k]} reached {x[k]:g}, past the limit of {limit:g} (@max_value)"
    for name in signal_now:
        if not abs(signal_now[name]) <= limit:
            return f"${name} reached {signal_now[name]:g}, past the limit of {limit:g} (@max_value)"
    return None

SETTLE = 1e-4               # @sim_time: auto stops once every value changes by less than this fraction of its size
MAX_SETTLE_STEPS = 200000   # ...or gives up after this many steps (a circuit that oscillates by itself never settles)

def repeat_period(components, signals):
    # how often the circuit's drive repeats: None if nothing repeats (only DC sources), otherwise
    # the shortest time after which every SIN is back where it started. A drive that never repeats is an error.
    for name in signals:
        if "code" in signals[name] and "_t" in signals[name]["code"].co_names:
            raise ValueError(f"@sim_time: auto can't be used with $t (${name} uses it); set @sim_time yourself")
    frequencies = []
    for comp in components:
        if "expr" in comp and "_t" in comp["expr"].co_names:
            raise ValueError(f"@sim_time: auto can't be used with $t ({comp['name']} uses it); set @sim_time yourself")
        if "arg_exprs" in comp:
            raise ValueError(f"@sim_time: auto can't be used with signals inside {comp['name']}'s source; set @sim_time yourself")
        if comp["type"] in ["V", "I"] and comp["source"] == "SWEEP":
            raise ValueError(f"@sim_time: auto can't be used with a SWEEP ({comp['name']}), which never settles; set @sim_time yourself")
        if comp["type"] in ["V", "I"] and comp["source"] == "SIN" and comp["args"][2] != 0:
            frequencies.append(Fraction(abs(comp["args"][2])).limit_denominator(1000000))
    if len(frequencies) == 0:
        return None
    common = frequencies[0]             # the biggest frequency that every frequency is a whole multiple of
    for f in frequencies[1:]:
        common = Fraction(math.gcd(common.numerator * f.denominator, f.numerator * common.denominator), common.denominator * f.denominator)
    period = float(1 / common)
    if period > 100 / float(min(frequencies)):
        raise ValueError("@sim_time: auto needs the SIN frequencies to line up again within 100 cycles of the slowest; set @sim_time yourself")
    return period

def time_scale(settings):
    # a rough length for the run, used to size the first tiny steps
    if settings["sim_time"] != "auto":
        return settings["sim_time"]
    if settings["period"] is not None:
        return settings["period"]
    return 1e-3

def new_watch(settings, x):
    return {"period": settings["period"], "scale": numpy.abs(x), "min_end": max(settings.get("check_times", []) + [0.0]),
            "start": None, "low": None, "high": None, "quiet": 0, "cycle": 1, "t_prev": 0.0, "x_prev": x}

def next_mark(watch):
    return watch["cycle"] * watch["period"]

def quiet_windows(watch, t, x):
    if watch["start"] is None:
        watch["start"], watch["low"], watch["high"] = t, x.copy(), x.copy()
    watch["low"] = numpy.minimum(watch["low"], x)
    watch["high"] = numpy.maximum(watch["high"], x)
    if t < 1.5 * watch["start"]:
        return False
    if numpy.all(watch["high"] - watch["low"] <= SETTLE * watch["scale"] + 1e-12):
        watch["quiet"] += 1
    else:
        watch["quiet"] = 0
    watch["start"], watch["low"], watch["high"] = t, x.copy(), x.copy()
    return watch["quiet"] >= 2

def settled(watch, t, x):
    watch["scale"] = numpy.maximum(watch["scale"], numpy.abs(x))
    if watch["period"] is None:
        done = quiet_windows(watch, t, x)
    else:
        done = False
        while t >= next_mark(watch) * (1 - 1e-12):
            fraction = (next_mark(watch) - watch["t_prev"]) / (t - watch["t_prev"])
            mark = watch["x_prev"] + (x - watch["x_prev"]) * fraction
            done = quiet_windows(watch, next_mark(watch), mark)
            watch["cycle"] += 1
        watch["t_prev"], watch["x_prev"] = t, x
    return done and t >= watch["min_end"]

def record(settings, values, components, x, node_index, signal_now):
    for i in range(len(settings["outputs"])):
        output = settings["outputs"][i]
        if output[0] == "frequency":
            output = output[1:]
        if output[0].startswith("$"):
            values[i].append(signal_now[output[0][1:]])
        else:
            values[i].append(get_output(output, components, x, node_index))

def run_fixed(components, signals, controls, node_index, N, x, settings, times, values, limit):
    dt = settings["time_step"]
    watch = None
    if settings["sim_time"] == "auto":
        watch = new_watch(settings, numpy.array(x))
        steps = MAX_SETTLE_STEPS
    else:
        steps = round(settings["sim_time"] / dt)
        if steps < 1:
            raise ValueError(f"sim_time ({settings['sim_time']:g} s) must be longer than time_step {format_value(dt, "s")} ({dt:.3g} s)")
    for step in range(1, steps + 1):
        t = step * dt
        try:
            x = advance(components, signals, controls, node_index, N, x, dt, t, settings["sim_time"])
            signal_now = compute_signals(signals, components, x, node_index, t)
            problem = find_runaway(x, signal_now, components, node_index, limit)
            if problem is not None:
                raise SimulationStopped(problem)
        except SimulationStopped as error:
            settings["stopped"] = f"the simulation stopped at {format_value(t, 's')}: {error}"
            return
        times.append(t)
        record(settings, values, components, x, node_index, signal_now)
        if watch is not None and settled(watch, t, numpy.array(x)):
            return
    if watch is not None:
        settings["stopped"] = f"the simulation stopped at {format_value(t, 's')}: it didn't settle within {MAX_SETTLE_STEPS} steps (it may oscillate by itself), so set @sim_time yourself"

def run_auto(components, signals, controls, node_index, N, x, settings, times, values, limit):
    sim_time = settings["sim_time"]
    accuracy = settings.get("accuracy", DEFAULT_ACCURACY)
    x = numpy.array(x)
    watch = None
    stops = settings.get("check_times", [])
    if sim_time == "auto":
        watch = new_watch(settings, x)
        if settings["period"] is not None:
            longest = settings.get("max_step", settings["period"] / 20)
        else:
            longest = settings.get("max_step", None)
    else:
        longest = settings.get("max_step", sim_time / MIN_POINTS)
        stops = stops + [sim_time]
    history = [(0.0, x)]
    scale = numpy.abs(x)
    shortest = time_scale(settings) * 1e-15
    h = time_scale(settings) * 1e-9
    if longest is not None:
        h = min(h, longest)
    t = 0.0
    t_new = 0.0
    try:
        while watch is not None or t < sim_time:
            upcoming = [s for s in stops if s > t]
            if watch is not None and watch["period"] is not None:
                upcoming.append(next_mark(watch))
            if len(upcoming) > 0:
                stop = min(upcoming)
            else:
                stop = math.inf
            remaining = stop - t
            if remaining <= h:
                h_try = remaining
            elif remaining < 2 * h:
                h_try = remaining / 2
            else:
                h_try = h
            if h_try == remaining:
                t_new = stop
            else:
                t_new = t + h_try
            try:
                x_new = numpy.array(solve_step(components, signals, controls, node_index, N, x, h_try, t_new, sim_time))
            except (NoConvergence, ValueError, numpy.linalg.LinAlgError) as error:
                h = h_try / 4
                if h < shortest:
                    raise SimulationStopped(f"{error}, even with a step of {format_value(h_try, 's')}")
                continue
            if len(history) == 3:
                ratio = error_ratio(x_new, predict(history, t_new), history, t_new, numpy.maximum(scale, numpy.abs(x_new)), accuracy)
            else:
                ratio = 0.0
            if ratio > 1:
                h = h_try * max(0.2, 0.9 * ratio ** (-1 / 3))
                if h < shortest:
                    raise SimulationStopped("the steps had to get too small to keep the error down")
                continue
            update_states(components, x_new, node_index, h_try)
            t = t_new
            x = x_new
            history = (history + [(t, x)])[-3:]
            scale = numpy.maximum(scale, numpy.abs(x))
            signal_now = compute_signals(signals, components, x, node_index, t)
            problem = find_runaway(x, signal_now, components, node_index, limit)
            if problem is not None:
                raise SimulationStopped(problem)
            times.append(t)
            record(settings, values, components, x, node_index, signal_now)
            if ratio == 0:
                growth = MAX_GROWTH
            else:
                growth = min(MAX_GROWTH, 0.9 * ratio ** (-1 / 3))
            if watch is not None:
                if settled(watch, t, x):
                    return
                if len(times) >= MAX_SETTLE_STEPS:
                    raise SimulationStopped(f"it didn't settle within {MAX_SETTLE_STEPS} steps (it may oscillate by itself), so set @sim_time yourself")
            h = max(h_try * growth, h)
            if longest is not None:
                h = min(h, longest)
            else:
                h = min(h, max(t / 10, h_try))
    except SimulationStopped as error:
        settings["stopped"] = f"the simulation stopped at {format_value(t_new, 's')}: {error}"

def run_sim(components, settings):
    values = []
    dt = settings["time_step"]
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
        elif components[i]["type"] in ["V", "I"]:
            components[i]["angle_prev"] = 0.0
            components[i]["f_prev"] = 0.0
    signals = settings["signals"]
    signal_now = {}
    for name in signals:
        if "code" in signals[name]:
            try:
                signal_now[name] = run_expression(signals[name]["code"], signal_now)
            except Exception as error:
                raise ValueError(f"at 0 s, ${name} (line {signals[name]['line'] + 1}) couldn't be worked out ({error})")
        else:
            signal_now[name] = 0.0
    update_values(components, signal_now, 0)
    controls = None
    for comp in components:
        if comp["type"] in ["D", "M"]:
            controls = []
    for comp in components:
        if "expr" in comp or "arg_exprs" in comp:
            controls = find_controls(signals, components, node_index)
    limit = settings.get("max_value", 1e9)
    if settings["sim_time"] == "auto":
        settings["period"] = repeat_period(components, signals)
    if dt == "auto":
        start_dt = time_scale(settings) * 1e-6
    else:
        start_dt = dt
    try:
        x = initial_state(components, signals, controls, node_index, N, start_dt, settings["sim_time"])
    except NoConvergence as error:
        raise ValueError(f"couldn't work out the starting state at 0 s: {error}")
    if dt == "auto":
        run_auto(components, signals, controls, node_index, N, x, settings, times, values, limit)
    else:
        run_fixed(components, signals, controls, node_index, N, x, settings, times, values, limit)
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

def get_output(output, components, x, node_index, dt=None):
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
        if comp["type"] in ["C", "L"] and dt is not None:
            v = voltage(comp["nodes"][0], x, node_index) - voltage(comp["nodes"][1], x, node_index)
            if comp["type"] == "C":
                return 2 * (comp["value"] * v - comp["q_prev"]) / dt - comp["i_prev"]
            return (comp["phi_prev"] + dt / 2 * (v + comp["v_prev"])) / comp["value"]
        if comp["type"] == "L":
            return comp["i_prev"]
        if comp["type"] == "C":
            return comp["i_prev"]
        if comp["type"] == "I":
            return comp["i_now"]
        if comp["type"] == "D":
            v = voltage(comp["nodes"][0], x, node_index) - voltage(comp["nodes"][1], x, node_index)
            return diode.current(comp, v)[0]
        if comp["type"] == "M":
            vd, vg, vs = [voltage(node, x, node_index) for node in comp["nodes"]]
            return mosfet.current(comp, vg, vd, vs)[0]          # drain to source
        else:
            raise ValueError(f"No component of type '{comp['type']}'")
    else:
        raise ValueError(f"No output type '{output_type}'")