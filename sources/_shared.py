import math

def turn(comp, freq, t, dt):
    # the wave's angle at time t: the angle so far plus this step's share, using the average of the
    # old and new frequency, so a changing frequency (SWEEP, or a signal inside SIN) stays smooth
    comp["f_now"] = freq
    if t == 0:
        comp["angle_now"] = 0.0
    else:
        comp["angle_now"] = comp["angle_prev"] + 2 * math.pi * (comp["f_prev"] + freq) / 2 * dt
    return comp["angle_now"]

def start_angle(comp):
    comp["angle_prev"] = 0.0
    comp["f_prev"] = 0.0

def start_step_angle(comp):
    comp["f_prev"] = comp["f_now"]

def accept_angle(comp):
    comp["angle_prev"] = comp["angle_now"]
    comp["f_prev"] = comp["f_now"]

def nothing(*args):
    pass

def no_corner(comp, t):
    return None

def always(comp, t):
    return True

def unknown_repeat(comp):
    raise ValueError(f"@sim_time: auto doesn't know when {comp['name']}'s {comp['source']} repeats; set @sim_time yourself")

DEFAULTS = {
    "start": nothing,               # start(comp): set up its state before the run
    "start_step": nothing,          # start_step(comp): after each tiny start-up step
    "accept": nothing,              # accept(comp): after each accepted step
    "repeats": unknown_repeat,      # repeats(comp): how often it repeats (a frequency), or None if it never changes
    "next_corner": no_corner,       # next_corner(comp, t): the next time after t where it bends sharply, or None
    "args_due": always,             # args_due(comp, t): whether its $ signal arguments should be worked out again at t    
}