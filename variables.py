import math
import re
from ai_generated.units import parse_value
from measurements import BY_NAME as MEASUREMENTS

# Names an expression is allowed to use, besides numbers and variables.
FUNCTIONS = {"pi": math.pi, "e": math.e, "sqrt": math.sqrt, "exp": math.exp,
             "log": math.log, "log10": math.log10, "sin": math.sin, "cos": math.cos,
             "tan": math.tan, "abs": abs, "min": min, "max": max}

VARIABLE = re.compile(r"\$([A-Za-z_]\w*)")          # $ then a name: $R, $f_c, $R2
NUMBER = re.compile(r"(?<![\w.])\d+\.?\d*(?:[eE][+-]?\d+)?[A-Za-z]*")   # 10, 4.7k, 1e-6, 1meg, 10us
BRACES = re.compile(r"\{([^{}]*)\}")                 # {anything without braces inside}


def replace_variables(text, variables, signals, i):
    def swap(match):
        name = match.group(1)
        if name in variables:
            return repr(variables[name])
        if name in signals:
            return match.group(0)
        raise ValueError(f"Line {i + 1}: ${name} is used before it is defined")
    return VARIABLE.sub(swap, text)


def compile_expression(text, i):
    try:
        python_text = NUMBER.sub(lambda m: repr(parse_value(m.group(0))), text)
        python_text = VARIABLE.sub(lambda m: "_" + m.group(1), python_text)
        python_text = python_text.replace("^", "**")
        return compile(python_text, "<expression>", "eval")
    except Exception as error:
        raise ValueError(f"Line {i + 1}: can't read '{text}' ({error})")


def run_expression(code, signal_now):
    names = dict(FUNCTIONS)
    for name in signal_now:
        names["_" + name] = signal_now[name]
    return float(eval(code, {"__builtins__": {}}, names))


def evaluate(text, i):
    code = compile_expression(text, i)
    try:
        return run_expression(code, {})
    except Exception as error:
        raise ValueError(f"Line {i + 1}: can't work out '{text}' ({error})")


def define(line, variables, signals, i):
    match = re.match(r"\$([A-Za-z_]\w*)\s*=?\s*(.*)", line)
    if match is None or match.group(2) == "":
        raise ValueError(f"Line {i + 1}: a variable line looks like '$name = value'")
    name, text = match.group(1), match.group(2)
    if name == "t":
        raise ValueError(f"Line {i + 1}: $t is the built-in time, so it can't be redefined")
    variables.pop(name, None)
    signals.pop(name, None)

    kind = text.split(",")[0].strip().lower()
    if kind in MEASUREMENTS:
        raise ValueError(f"Line {i + 1}: {kind} can't be a variable yet; use '@output: {kind}, ...' instead")
    if kind in ["voltage", "current"]:
        signals[name] = {"form": [v.strip() for v in text.split(",")], "line": i}
        return
    text = replace_variables(text, variables, signals, i)
    if text.startswith("{") and text.endswith("}"):
        text = text[1:-1]
    if "$" in text:
        signals[name] = {"code": compile_expression(text, i), "line": i}
    else:
        variables[name] = evaluate(text, i)


def substitute(line, variables, signals, i):
    line = replace_variables(line, variables, signals, i)
    def work_out(match):
        if "$" in match.group(1):
            return match.group(0)
        return repr(evaluate(match.group(1), i))
    return BRACES.sub(work_out, line)