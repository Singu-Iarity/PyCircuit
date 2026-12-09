# AI-generated (Claude).
# Converts value strings like "10us", "4.7k", "1meg", or "1e-5" into floats in base units.

PREFIXES = {"T": 1e12, "G": 1e9, "meg": 1e6, "M": 1e6, "k": 1e3,
            "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}

# Allowed units, compared in lowercase. "" means no unit was given.
UNITS = ["", "v", "a", "ohm", "f", "h", "s", "hz"]


def parse_value(text):
    text = text.strip()

    # Plain numbers and e-notation ("10", "4.7", "1e-5") need no prefix handling.
    try:
        return float(text)
    except ValueError:
        pass

    # Find where the number ends and the suffix (prefix + unit) begins.
    end = 0
    while end < len(text) and (text[end].isdigit() or text[end] in ".+-"):
        end += 1
    number = text[:end]
    suffix = text[end:]

    if number == "":
        raise ValueError(f"'{text}' does not start with a number")

    # The prefix must come right after the number. Check "meg" before the
    # single letters so "1meg" isn't read as 1 milli + "eg".
    multiplier = 1
    if suffix.startswith("meg"):
        multiplier = PREFIXES["meg"]
        suffix = suffix[3:]
    elif suffix != "" and suffix[0] in PREFIXES:
        multiplier = PREFIXES[suffix[0]]
        suffix = suffix[1:]

    # Whatever is left is the unit. It isn't used, but a typo should be an error.
    if suffix.lower() not in UNITS:
        raise ValueError(f"'{text}' has an unknown unit '{suffix}'")

    return float(number) * multiplier


if __name__ == "__main__":
    tests = {"10": 10, "1e-5": 1e-5, "10us": 1e-5, "20ms": 0.02, "4.7k": 4700,
             "4.7uF": 4.7e-6, "1meg": 1e6, "1M": 1e6, "1F": 1, "1f": 1e-15,
             "10ohm": 10, "1kHz": 1000, "5V": 5}
    for text, expected in tests.items():
        result = parse_value(text)
        status = "ok" if abs(result - expected) <= abs(expected) * 1e-9 else "FAIL"
        print(f"{status:4} {text:>6} -> {result}")
