# Range membership compares numerically: only integral real values with no
# imaginary part match, and float/complex operands are evaluated once.

print(2.5 in range(4), 2.5 not in range(4))
print(2.0 in range(4), -0.0 in range(4), float("nan") in range(4), float("inf") in range(4))
print(2 + 0j in range(4), 2 + 1j in range(4), 2.0 + 0j in range(4), 2.5 + 0j in range(4))
print(True in range(4), False in range(4), 2 in range(4), -1 in range(4), 4 in range(4))
print(3 in range(4), 3 not in range(4))
print(9223372036854775808.0 in range(-9223372036854775807 - 1, -9223372036854775807))

events = []


def left_float():
    events.append("left")
    return 2.5


def left_complex():
    events.append("left")
    return 2 + 0j


def right_range():
    events.append("right")
    return range(4)


print(left_float() in right_range(), events)
events = []
print(left_float() not in right_range(), events)
events = []
print(left_complex() in right_range(), events)
events = []
print(left_float() in range(4), events)
events = []
print(2.5 in right_range(), events)
events = []
print((2 + 1j) in right_range(), events)
try:
    print(2.5 in range(0, 1, 0))
except ValueError as err:
    print("ValueError", err)
try:
    print(2.5 not in range(0, 1, 0))
except ValueError as err:
    print("ValueError", err)
