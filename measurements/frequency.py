NAME = "frequency"
SYMBOL = "f"
UNIT = "Hz"
HYSTERESIS = 0.02       # 2% of the signal's full swing (max - min)

def rising_crossings(times, signal):
    if len(signal) < 2:
        return []
    area = 0
    for k in range(1, len(signal)):
        area += (signal[k] + signal[k - 1]) / 2 * (times[k] - times[k - 1])
    middle = area / (times[-1] - times[0])
    swing = max(signal) - min(signal)
    if swing <= 1e-9 * max(abs(max(signal)), abs(min(signal)), 1e-30):
        return []
    low = middle - HYSTERESIS * swing

    crossings = []
    armed = signal[0] < low
    for k in range(1, len(signal)):
        if signal[k] < low:
            armed = True
        elif armed and signal[k - 1] < middle <= signal[k]:
            fraction = (middle - signal[k - 1]) / (signal[k] - signal[k - 1])
            crossings.append(times[k - 1] + fraction * (times[k] - times[k - 1]))
            armed = False
    return crossings

def series(times, signal):
    crossings = rising_crossings(times, signal)
    result = []
    c = 0
    frequency = 0.0
    for t in times:
        while c < len(crossings) and crossings[c] <= t:
            if c > 0:
                frequency = 1 / (crossings[c] - crossings[c - 1])
            c += 1
        result.append(frequency)
    return result