import re
from expression import compile_expression, run_expression
from measurements import BY_NAME as MEASUREMENTS

VARIABLE = re.compile(r"\$([A-Za-z_]\w*)")          # $ then a name: $R, $f_c, $R2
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