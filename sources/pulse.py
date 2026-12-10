import math

NAME = "PULSE"

def check(args, i):
    if len(args) not in [6, 7]:
        raise ValueError(f"Line {i + 1}: PULSE needs (V1 V2 delay rise fall width [period])")
    if len(args) == 6:
        args.append(0.0)                    # no period: one pulse only
    # a None is a $ signal, only known once the run starts
    v1, v2, delay, rise, fall, width, period = args
    for name, value in [("delay", delay), ("width", width)]:
        if value is not None and value < 0:
            raise ValueError(f"Line {i + 1}: a PULSE's {name} can't be negative")
    for name, value in [("rise", rise), ("fall", fall)]:
        if value is not None and value <= 0:
            raise ValueError(f"Line {i + 1}: a PULSE's {name} time must be greater than 0 (an instant jump can't be followed; something short like 1n acts the same)")
    if period is not None and period < 0:
        raise ValueError(f"Line {i + 1}: a PULSE's period can't be negative")
    if None not in [rise, fall, width, period] and period > 0 and period < rise + width + fall:
        raise ValueError(f"Line {i + 1}: a PULSE's period must be at least rise + width + fall")

def value(comp, t, dt, sim_time):
    v1, v2, delay, rise, fall, width, period = comp["args"]
    if t < delay:
        return v1
    into = t - delay                        # how far into the pulse train we are
    if period > 0:
        into = into % period                # ...and into this period
    if into < rise:
        return v1 + (v2 - v1) * into / rise
    into -= rise
    if into < width:
        return v2
    into -= width
    if into < fall:
        return v2 + (v1 - v2) * into / fall
    return v1

def next_corner(comp, t):
    # the next time after t where the pulse bends, so automatic steps land on it instead of skipping
    # over it (a step longer than the pulse could otherwise miss the whole pulse)
    v1, v2, delay, rise, fall, width, period = comp["args"]
    close = 1e-9 * max(period, rise + width + fall, delay)     # closer than this counts as already there
    start = delay                                   # when the pulse we're in (or the first one) starts
    if period > 0 and t > delay:
        start = delay + math.floor((t - delay) / period) * period
    starts = [start]
    if period > 0:
        starts.append(start + period)               # the next pulse too, in case this one is all behind us
    for s in starts:
        for corner in [s, s + rise, s + rise + width, s + rise + width + fall]:
            if corner > t + close:
                return corner
    return None

def args_due(comp, t):
    # A PULSE works out its $ signal arguments only at the start of the run and at the start of each
    # period, like a real PWM chip that sets each cycle's width as the cycle begins. If the width followed
    # a signal all the time, the corner where the pulse ends would move every step, and the automatic
    # steps would chase it, each one tinier than the last.
    v1, v2, delay, rise, fall, width, period = comp["args"]
    if delay is None or period is None:
        return True                         # not worked out yet
    period_now = -1                         # which period we're in (-1: before the first one)
    if period > 0 and t >= delay:
        period_now = math.floor((t - delay) / period * (1 + 1e-12))
    if t > 0 and comp.get("period_now") == period_now:
        return False
    comp["period_now"] = period_now
    return True

def repeats(comp):
    period = comp["args"][6]
    if period == 0:
        raise ValueError(f"@sim_time: auto needs {comp['name']}'s PULSE to have a period; set @sim_time yourself")
    return 1 / period