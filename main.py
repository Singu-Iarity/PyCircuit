import os
import sys
os.environ["OPENBLAS_NUM_THREADS"] = "1"
import time
import numpy
from load import parse_lines
from solver import run_sim
from output import show_results, format_value, progress_reporter

if len(sys.argv) > 1:
    intake = sys.argv[1]            # python main.py my_circuit.pycir
else:
    intake = input("please enter your first line of data or path to file: ")

try:
    with open(intake, "r") as file:
        input_path = intake
        print(f"{intake} detected as filepath, parsing file...")
        lst = file.readlines()
    try:
        components, settings, expect = parse_lines(lst)
    except ValueError as error:
        print(f"Error in {intake}: {error}")
        exit()

except OSError:
    if intake.strip().lower() == "test":
        from ai_generated.run_tests import main
        main()
        exit()
    input_path = None
    lst = []
    print(f"{intake} not detected as valid filepath, continuing with manual text entry.")
    print("please enter each line of code. when you are done, submit an empty line. type 'quit' to stop.")
    input_line = intake
    while True:
        if input_line.strip().lower() == "quit":
            exit()
        if input_line == "":
            try:
                components, settings, expect = parse_lines(lst)
                break
            except ValueError as error:
                print(f"  The circuit isn't complete yet: {error}")
                print("  Add the missing lines, then submit an empty line again.")
        else:
            try:
                parse_lines(lst + [input_line], final=False)
                lst.append(input_line)
            except ValueError as error:
                print(f"  {error}")
                print("  That line was not added, please type it again.")
        input_line = input(f"Line {len(lst) + 1}: ")


if expect is not None:
    warnings = [check["warning"] for check in expect["checks"] if "warning" in check]
    if len(warnings) > 0:
        for warning in warnings:
            print(f"Warning: {warning}")
        answer = input("Is this the tolerance you meant? (y/n): ")
        if answer.strip().lower() not in ["y", "yes"]:
            print("Stopping. Fix the @tolerance line and run again.")
            exit()
print("Program compiled successfully, beginning computation...")
start = time.perf_counter()
progress = progress_reporter(settings["sim_time"])
try:
    times, values = run_sim(components, settings, progress)
except ValueError as error:
    progress(None)
    print(f"Error: {error}")
    exit()
except numpy.linalg.LinAlgError:
    progress(None)
    print("Error: the circuit can't be solved. Check that every part of the circuit connects")
    print("back to ground, that no node is fed only by current sources, and that no loop is")
    print("made only of voltage sources.")
    exit()
elapsed = time.perf_counter() - start
progress(None)
print("Program ran successfully, printing result...")
show_results(settings, times, values, input_path, len(components), elapsed, expect)