# AI-generated (Claude).
# Runs every .pycir file in tests/ that has an #expect block and reports PASS/FAIL.
#
# Run from anywhere with:  python ai_generated/run_tests.py
#                     or:  python -m ai_generated.run_tests   (from the project root)

import os
os.environ["OPENBLAS_NUM_THREADS"] = "1"     # same as main.py: one thread is far faster for these small matrices
import sys

# Make the project root importable (so "import load" works) no matter where this is run from.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from load import parse_lines
from solver import run_sim
from output import check_expect

TESTS_DIR = os.path.join(PROJECT_ROOT, "tests")


def run_one(path):
    """Returns (status, message) for one test file. status is PASS, FAIL, SKIP, or ERROR."""
    with open(path) as file:
        components, settings, expect = parse_lines(file.readlines())

    if expect is None:
        return "SKIP", "no #expect block"

    times, values = run_sim(components, settings)
    if "stopped" in settings:
        return "ERROR", settings["stopped"]
    # same comparison main.py uses, so the two can't disagree
    lines = []
    failed = 0
    for check in expect["checks"]:
        status, message = check_expect(check, settings, times, values)
        if status == "FAIL":
            failed += 1
        if "warning" in check:
            message += f"  [warning: {check['warning']}]"
        lines.append(f"{status}: {message}")
    status = "FAIL" if failed else "PASS"
    if len(lines) == 1:
        return status, lines[0].split(": ", 1)[1]     # one check: same one-line format as before
    summary = f"{len(lines) - failed}/{len(lines)} checks passed"
    for line in lines:
        summary += "\n" + " " * 7 + line
    return status, summary


def main():
    names = sorted(os.listdir(TESTS_DIR))
    counts = {"PASS": 0, "FAIL": 0, "SKIP": 0, "ERROR": 0}

    for name in names:
        path = os.path.join(TESTS_DIR, name)
        if not os.path.isfile(path) or not name.endswith(".pycir"):
            continue
        try:
            status, message = run_one(path)
        except Exception as e:
            # A crash in one test shouldn't stop the others from running.
            status, message = "ERROR", f"{type(e).__name__}: {e}"
        counts[status] += 1
        print(f"{status:5}  {name:40}  {message}")

    ran = counts["PASS"] + counts["FAIL"] + counts["ERROR"]
    print()
    print(f"{counts['PASS']}/{ran} passed", end="")
    if counts["SKIP"]:
        print(f", {counts['SKIP']} skipped", end="")
    print()

    # Exit code 1 if anything failed, so it can be used in scripts later.
    if counts["FAIL"] or counts["ERROR"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
