NAME = "DC"

def check(args, i):
    raise ValueError(f"Line {i + 1}: DC doesn't use brackets; write DC 5 or just 5")

def value(comp, t, dt, sim_time):
    return comp["value"]

def repeats(comp):
    return None