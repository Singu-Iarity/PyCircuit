from ai_generated.units import parse_value
from expression import compile_expression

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

def read_model(spec, i, whose):
    if "$" in spec:
        raise ValueError(f"Line {i + 1}: {whose} settings can't use signal variables")
    if "(" not in spec:
        return spec.strip().upper(), []
    if not spec.endswith(")"):
        raise ValueError(f"Line {i + 1}: '{spec}' is missing a closing ')'")
    model = spec[:spec.index("(")].strip().upper()
    args = [parse_value(a) for a in split_args(spec[spec.index("(") + 1:-1])]
    return model, args

def read_positive(name, spec, i):
    if "$" in spec:
        return {"value": 0.0, "expr": read_expression(spec, i)}
    value = parse_value(spec)
    if value <= 0:
        raise ValueError(f"Line {i + 1}: {name} needs a value greater than 0")
    return {"value": value}