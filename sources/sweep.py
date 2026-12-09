import math
from sources._shared import turn, start_angle, start_step_angle, accept_angle

NAME = "SWEEP"

def check(args, i):
    if len(args) != 4:
        raise ValueError(f"Line {i + 1}: SWEEP needs (V_min V_max f_min f_max)")

def value(comp, t, dt, sim_time):
    v_min, v_max, f_min, f_max = comp["args"]
    offset = (v_max + v_min) / 2
    amplitude = (v_max - v_min) / 2
    freq = f_min + (f_max - f_min) * t / sim_time
    return offset + amplitude * math.sin(turn(comp, freq, t, dt))

start = start_angle              # the running angle, kept the same way as SIN's
start_step = start_step_angle
accept = accept_angle

def repeats(comp):
    raise ValueError(f"@sim_time: auto can't be used with a SWEEP ({comp['name']}), which never settles; set @sim_time yourself")