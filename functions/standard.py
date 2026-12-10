import math

# name: (function, fewest values it takes, most values it takes or None for no limit)
FUNCTIONS = {
    "sqrt": (math.sqrt, 1, 1),
    "exp": (math.exp, 1, 1),
    "log": (math.log, 1, 1),        # natural log
    "log10": (math.log10, 1, 1),
    "sin": (math.sin, 1, 1),
    "cos": (math.cos, 1, 1),
    "tan": (math.tan, 1, 1),
    "abs": (abs, 1, 1),
    "min": (min, 2, None),
    "max": (max, 2, None),
}

CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}