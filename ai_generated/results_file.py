# AI-generated (Claude).
# Writes simulation results to a CSV file: one column per output, one row per time step.

import csv


def write_results(times, values, labels, path):
    """
    times:  list of time values, one per step
    values: list of lists, values[i][j] = output i at time step j
    labels: list of column names, labels[i] names values[i]
    path:   file to write, e.g. "RC_test_results.csv"
    """
    # newline="" stops Windows from adding a blank line between rows.
    with open(path, "w", newline="") as file:
        writer = csv.writer(file)
        # The csv module puts quotes around any field containing a comma,
        # so labels like "V(in,1) [V]" stay in one column.
        writer.writerow(["time (s)"] + labels)
        for j in range(len(times)):
            row = [times[j]]
            for i in range(len(values)):
                row.append(values[i][j])
            writer.writerow(row)
