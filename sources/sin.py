import math
from sources._shared import turn, start_angle, start_step_angle, accept_angle

NAME = "SIN"

def check(args, i):
    if len(args) not in [3, 4]:
        raise ValueError(f"Line {i + 1}: SIN needs (offset amplitude freq [phase])")
    if len(args) == 3:
        args.append(0)

def value(comp, t, dt, sim_time):
    offset, amplitude, freq, phase = comp["args"]
    return offset + amplitude * math.sin(turn(comp, freq, t, dt) + math.radians(phase))

start = start_angle              # the running angle lives in _shared.py, since SWEEP keeps one too
start_step = start_step_angle
accept = accept_angle

def repeats(comp):
    freq = comp["args"][2]
    if freq == 0:
        return None
    return freq