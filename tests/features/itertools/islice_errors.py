from itertools import islice

try:
    islice([1, 2, 3], -1)
except ValueError as e:
    print("stop", e)
try:
    islice([1, 2, 3], 0, -1)
except ValueError as e:
    print("stop3", e)
try:
    islice([1, 2, 3], -1, 2)
except ValueError as e:
    print("start", e)
try:
    islice([1, 2, 3], 0, 5, 0)
except ValueError as e:
    print("step0", e)
try:
    islice([1, 2, 3], 1, 5, -2)
except ValueError as e:
    print("stepneg", e)
