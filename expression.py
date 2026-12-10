from ai_generated.units import parse_value
from functions import FUNCTIONS, CONSTANTS

# PyCircuit's own reader for the math in { } and on $ lines.
# compile_expression reads the text once, while loading, into a tree; run_expression works the tree out
# whenever it's needed (every step, for signals). A tree is made of tuples:
#   ("number", 4700.0)              a number
#   ("signal", "Vo")                a signal's value ($Vo)
#   ("negate", tree)                minus something
#   ("+", left, right)              also "-", "*", "/", "^" and the comparisons, which give 1 or 0
#   ("call", "max", [trees])        a function from the functions/ folder

COMPARISONS = ["<", ">", "<=", ">=", "==", "!="]

def read_name(text, k):
    # the end of a name that starts at k: letters, digits and _
    while k < len(text) and (text[k].isalnum() or text[k] == "_"):
        k += 1
    return k

def tokenize(text):
    # split the text into pieces: ("number", "4.7k"), ("signal", "Vo"), ("name", "max") or ("symbol", "+")
    tokens = []
    k = 0
    while k < len(text):
        char = text[k]
        if char.isspace():
            k += 1
        elif char.isdigit() or (char == "." and text[k + 1:k + 2].isdigit()):
            start = k
            while k < len(text) and (text[k].isdigit() or text[k] == "."):
                k += 1
            if text[k:k + 1] in ["e", "E"]:         # an exponent like 1e-6, only if a digit follows the e
                j = k + 1
                if text[j:j + 1] in ["+", "-"]:
                    j += 1
                if text[j:j + 1].isdigit():
                    k = j
                    while k < len(text) and text[k].isdigit():
                        k += 1
            while k < len(text) and text[k].isalpha():      # a prefix and unit, like the "kHz" of 1.5kHz
                k += 1
            tokens.append(("number", text[start:k]))
        elif char == "$":
            end = read_name(text, k + 1)
            if end == k + 1:
                raise ValueError("a '$' needs a name right after it")
            tokens.append(("signal", text[k + 1:end]))
            k = end
        elif char.isalpha() or char == "_":
            end = read_name(text, k)
            tokens.append(("name", text[k:end]))
            k = end
        elif text[k:k + 2] == "**":
            raise ValueError("use ^ for powers, not **")
        elif text[k:k + 2] in ["<=", ">=", "==", "!="]:
            tokens.append(("symbol", text[k:k + 2]))
            k += 2
        elif char in "+-*/^(),<>":
            tokens.append(("symbol", char))
            k += 1
        else:
            raise ValueError(f"'{char}' can't be used in math")
    return tokens

def is_symbol(tokens, k, symbols):
    return k < len(tokens) and tokens[k][0] == "symbol" and tokens[k][1] in symbols

# Each read_ function reads one kind of piece starting at token k, and returns (tree, the token after it).
# They call each other from the loosest-binding operator to the tightest, which is what makes
# 1 + 2 * 3 come out as 1 + (2 * 3): the * is read deeper down, so it ends up inside the +.

def read_comparison(tokens, k):
    left, k = read_sum(tokens, k)
    if is_symbol(tokens, k, COMPARISONS):
        symbol = tokens[k][1]
        right, k = read_sum(tokens, k + 1)
        left = (symbol, left, right)
    return left, k

def read_sum(tokens, k):
    left, k = read_product(tokens, k)
    while is_symbol(tokens, k, ["+", "-"]):
        symbol = tokens[k][1]
        right, k = read_product(tokens, k + 1)
        left = (symbol, left, right)        # left to right: 1 - 2 - 3 is (1 - 2) - 3
    return left, k

def read_product(tokens, k):
    left, k = read_sign(tokens, k)
    while is_symbol(tokens, k, ["*", "/"]):
        symbol = tokens[k][1]
        right, k = read_sign(tokens, k + 1)
        left = (symbol, left, right)
    return left, k

def read_sign(tokens, k):
    if is_symbol(tokens, k, ["-"]):
        inner, k = read_sign(tokens, k + 1)
        return ("negate", inner), k
    if is_symbol(tokens, k, ["+"]):
        return read_sign(tokens, k + 1)
    return read_power(tokens, k)

def read_power(tokens, k):
    base, k = read_value(tokens, k)
    if is_symbol(tokens, k, ["^"]):
        power, k = read_sign(tokens, k + 1)     # right to left: 2^3^2 is 2^(3^2); and 2^-1 works
        return ("^", base, power), k
    return base, k

def read_value(tokens, k):
    if k == len(tokens):
        raise ValueError("it ends where a value should be")
    kind, text = tokens[k]
    if kind == "number":
        return ("number", parse_value(text)), k + 1
    if kind == "signal":
        return ("signal", text), k + 1
    if kind == "name":
        if text in CONSTANTS:
            return ("number", CONSTANTS[text]), k + 1
        if text not in FUNCTIONS:
            raise ValueError(f"'{text}' isn't a function or constant (a variable needs a $, like ${text})")
        return read_call(tokens, k)
    if text == "(":
        inner, k = read_comparison(tokens, k + 1)
        if not is_symbol(tokens, k, [")"]):
            raise ValueError("a '(' is missing its ')'")
        return inner, k + 1
    raise ValueError(f"expected a value where '{text}' is")

def read_call(tokens, k):
    name = tokens[k][1]
    if not is_symbol(tokens, k + 1, ["("]):
        raise ValueError(f"{name} needs brackets, like {name}(x)")
    k += 2
    args = []
    while True:
        arg, k = read_comparison(tokens, k)
        args.append(arg)
        if not is_symbol(tokens, k, [","]):
            break
        k += 1
    if not is_symbol(tokens, k, [")"]):
        raise ValueError(f"{name}( is missing its ')'")
    function, fewest, most = FUNCTIONS[name]
    if len(args) < fewest or (most is not None and len(args) > most):
        if fewest == most:
            wanted = f"{fewest}"
        elif most is None:
            wanted = f"{fewest} or more"
        else:
            wanted = f"{fewest} to {most}"
        raise ValueError(f"{name} takes {wanted} value{'s' if wanted != '1' else ''}, not {len(args)}")
    return ("call", name, args), k + 1

def signals_in(tree):
    # every signal name the tree uses
    if tree[0] == "number":
        return set()
    if tree[0] == "signal":
        return {tree[1]}
    if tree[0] == "call":
        parts = tree[2]
    else:
        parts = tree[1:]
    names = set()
    for part in parts:
        names |= signals_in(part)
    return names

def compile_expression(text, i):
    try:
        tokens = tokenize(text)
        if len(tokens) == 0:
            raise ValueError("it's empty")
        tree, k = read_comparison(tokens, 0)
        if k < len(tokens):
            if tokens[k][1] == ")":
                raise ValueError("a ')' has no '(' to match")
            raise ValueError(f"expected + - * / ^ or the end before '{tokens[k][1]}'")
    except ValueError as error:
        raise ValueError(f"Line {i + 1}: can't read '{text}' ({error})")
    return {"tree": tree, "signals": signals_in(tree), "text": text}

def run(tree, signal_now):
    kind = tree[0]
    if kind == "number":
        return tree[1]
    if kind == "signal":
        return signal_now[tree[1]]
    if kind == "negate":
        return -run(tree[1], signal_now)
    if kind == "call":
        values = [run(arg, signal_now) for arg in tree[2]]
        return FUNCTIONS[tree[1]][0](*values)
    a = run(tree[1], signal_now)
    b = run(tree[2], signal_now)
    if kind == "+":
        return a + b
    if kind == "-":
        return a - b
    if kind == "*":
        return a * b
    if kind == "/":
        return a / b
    if kind == "^":
        result = a ** b
        if isinstance(result, complex):         # Python's answer to (-8) ^ 0.5
            raise ValueError(f"({a:g}) ^ {b:g} has no real answer")
        return result
    if kind == "<":
        return float(a < b)
    if kind == ">":
        return float(a > b)
    if kind == "<=":
        return float(a <= b)
    if kind == ">=":
        return float(a >= b)
    if kind == "==":
        return float(a == b)
    return float(a != b)

def run_expression(expr, signal_now):
    return float(run(expr["tree"], signal_now))