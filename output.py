import os
import time
import matplotlib.pyplot as plt
from ai_generated.results_file import write_results
from measurements import BY_NAME as MEASUREMENTS

def format_value(number, unit):
    prefixes = [("T", 1e12), ("G", 1e9), ("M", 1e6), ("k", 1e3), ("", 1), ("m", 1e-3), ("u", 1e-6), ("n", 1e-9), ("p", 1e-12), ("f", 1e-15)]
    if number == 0:
        return f"0 {unit}"
    for prefix, factor in prefixes:
        if abs(number) >= factor:
            return f"{number / factor:.3g} {prefix}{unit}"
    return f"{number / 1e-15:.3g} f{unit}"

if __name__ == "__main__":
    for n in [0.1, 0.00316, 10, 4700, -0.0025, 0, 999.9, 1e-20]:
        print(n, "->", format_value(n, "V"))

def describe(output, value, sim_time):
    if output[0].startswith("$"):
        return f"The value of {output[0]} after {format_value(sim_time, "s")} is {value:.6g}"
    if output[0] in MEASUREMENTS:
        unit = MEASUREMENTS[output[0]].UNIT
        return f"The {output[0]} of {label(output[1:]).split(' [')[0]} after {format_value(sim_time, "s")} is {format_value(value, unit)} ({value:.6g} {unit})"
    if output[0] == "voltage":
        if len(output) != 3:
            return f"The voltage at node '{output[1]}' after {format_value(sim_time, "s")} is {format_value(value, "V")} ({value:.3g} V)"
        else:
            return f"The voltage between nodes '{output[1]}' and '{output[2]}' after {format_value(sim_time, "s")} is {format_value(value, "V")} ({value:.3g} V)"
    elif output[0] == "current":
        return f"The current through component '{output[1]}' after {format_value(sim_time, "s")} is {format_value(value, "A")} ({value:.3g} A)"
    else:
        raise ValueError(f"Output of type '{output[0]}' not supported.")

def print_summary(settings, times, values):
    for i in range(len(settings["outputs"])):
        print(describe(settings["outputs"][i], values[i][-1], times[-1]))

def label(output):
    if output[0].startswith("$"):
        return output[0]
    if output[0] in MEASUREMENTS:
        kind = MEASUREMENTS[output[0]]
        return f"{kind.SYMBOL}({label(output[1:]).split(' [')[0]}) [{kind.UNIT}]"
    if output[0] == "voltage":
        if len(output) != 3:
            return f"V({output[1]}) [V]"
        else:
            return f"V({output[1]},{output[2]}) [V]"
    elif output[0] == "current":
            return f"I({output[1]}) [A]"

def plot_results(settings, times, values, path, show=True):
    plots = [p for p in settings["plots"] if len(p["outputs"]) > 0]  # skip a @plot with no outputs
    custom_x = False
    for plot in plots:
        if "x" in plot:
            custom_x = True
    fig, axes = plt.subplots(len(plots), 1, sharex=not custom_x, squeeze=False, figsize=(7, 2.5 * len(plots) + 1))
    for p in range(len(plots)):
        plot = plots[p]
        ax = axes[p][0]
        if "x" in plot:
            xs = values[plot["x"]]
            ax.set_xlabel(label(settings["outputs"][plot["x"]]))
        else:
            xs = times
            ax.set_xlabel("Time (s)")
            if "xlim" in settings:
                ax.set_xlim(settings["xlim"])
        for i in plot["outputs"]:
            ax.plot(xs, values[i], label=label(settings["outputs"][i]), color=settings.get("colors", {}).get(i))
        if "ylabel" in plot:
            ax.set_ylabel(plot["ylabel"])
        elif len(plot["outputs"]) == 1:
            ax.set_ylabel(label(settings["outputs"][plot["outputs"][0]]))
        if plot["title"] is not None:
            ax.set_title(plot["title"])
        if len(plot["outputs"]) > 1:
            ax.legend()
        if "ylim" in plot:
            ax.set_ylim(plot["ylim"])
        ax.grid(True)
    fig.tight_layout()
    fig.savefig(path)
    if show:
        plt.show()
    else:
        plt.close(fig)

def check_expect(check, settings, times, values):
    if check["at"] is None:
        step = len(times) - 1
    else:
        step = 0
        for k in range(len(times)):
            if abs(times[k] - check["at"]) < abs(times[step] - check["at"]):
                step = k
    wanted = check["value"]
    got = values[check["output"]][step]
    if check["relative"]:
        allowed = check["tolerance"] * abs(wanted)
        tol_text = f"{check['tolerance'] * 100:g}%"
    else:
        allowed = check["tolerance"]
        tol_text = f"+/- {check['tolerance']:g}"
    error = abs(got - wanted)
    name = label(settings["outputs"][check["output"]])
    message = f"{name} at {format_value(times[step], 's')} expected {wanted:g} ({tol_text}), got {got:.6g}"
    if error <= allowed:
        return "PASS", message
    return "FAIL", message + f", off by {error:.3g}"

def output_path(settings, input_path, setting, default):
    # where a results file goes: @output_folder (read from the .pycir file's own folder if it's
    # relative), then the @plot_file / @results_file name, or the default name
    name = settings.get(setting, default)
    if os.path.splitext(name)[1] == "":
        name += os.path.splitext(default)[1]            # "rc" -> "rc.png"
    folder = settings.get("output_folder", "")
    if folder != "" and input_path is not None:
        folder = os.path.join(os.path.dirname(input_path), folder)
    if folder != "":
        os.makedirs(folder, exist_ok=True)
    return os.path.normpath(os.path.join(folder, name))

def show_results(settings, times, values, input_path, num_components, elapsed, expect):
    if input_path is None:
        base = "manual"
    else:
        base = os.path.splitext(os.path.basename(input_path))[0]
    if "stopped" in settings:
        print(f"Warning: {settings['stopped']}. The results below are up to that point.")
    if len(times) == 0:
        return
    print_summary(settings, times, values)
    print(f"Simulated {num_components} components over {len(times)} time steps in {format_value(elapsed, "s")} ({elapsed:.3g} s)")
    if expect is not None and "stopped" in settings:
        print("The #expect checks were skipped because the simulation stopped early.")
    elif expect is not None:
        for check in expect["checks"]:
            status, message = check_expect(check, settings, times, values)
            print(f"{status}: {message}")
    if settings.get("results_file", "").lower() != "none":
        path = output_path(settings, input_path, "results_file", base + "_results.csv")
        labels = [label(output) for output in settings["outputs"]]
        write_results(times, values, labels, path)
        print(f"Results saved to {path}")
    if settings["output_type"] in ["plot", "both"]:
        path = output_path(settings, input_path, "plot_file", base + ".png")
        print(f"Graph saved to {path}")
        plot_results(settings, times, values, path, settings.get("show_plot", True))

BAR_WIDTH = 30          # characters in the progress bar

def progress_reporter(sim_time):
    # makes a function for the solver to call after each step. It shows how far the run has got on one
    # line that updates in place, only for runs longer than a second, and at most 4 times a second
    state = {"start": time.perf_counter(), "last": 0.0, "shown": False}
    def report(t):
        now = time.perf_counter()
        if t is None:                               # the run is over: clear the line if anything was shown
            if state["shown"]:
                print("\r" + " " * 90 + "\r", end="", flush=True)
            return
        if now - state["start"] < 1 or now - state["last"] < 0.25:
            return
        state["last"] = now
        state["shown"] = True
        if sim_time == "auto":
            print(f"\r  simulating... t = {format_value(t, 's')}      ", end="", flush=True)
        else:
            fraction = min(1.0, t / sim_time)
            filled = int(BAR_WIDTH * fraction)
            bar = "#" * filled + "-" * (BAR_WIDTH - filled)
            print(f"\r  simulating [{bar}] {100 * fraction:5.1f}%  (t = {format_value(t, 's')})    ", end="", flush=True)
    return report

if __name__ == "__main__":
    from load import parse_lines
    from solver import run_sim
    with open("tests/RC_test.pycir") as file:
        components, settings, expect = parse_lines(file.readlines())
    times, values = run_sim(components, settings)
    plot_results(settings, times, values, "RC_test.png")