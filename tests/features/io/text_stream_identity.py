import io
import os
import sys

original = sys.stdout
print(original is sys.__stdout__, sys.stdin is not sys.stdout)
first = io.StringIO()
second = io.StringIO()
sys.stdout = first
copy = sys.stdout
sys.stdout = first
checks = [copy is sys.stdout, first is sys.stdout, second is not sys.stdout]
sys.stdout = second
checks.append(copy is not sys.stdout)
sys.stdout = None
checks.append(sys.stdout is None)
checks.append(sys.stdout is not first)
sys.stdout = original
print(checks)

def compare(flag, stream):
    file = stream if flag else None
    return file is sys.stdout

with open(os.devnull, "w") as file:
    with open(os.devnull, "w") as other:
        sys.stdout = file
        checks = [file is sys.stdout, sys.stdout is not other, file is not other,
                  compare(True, file), compare(False, file)]
        sys.stdout = original
print(checks)
