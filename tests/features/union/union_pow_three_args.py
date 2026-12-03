# The three-argument pow selects the int arm of a union at runtime.
values = [3, 1.5]
print(pow(values[0], -1, 7))
print(pow(values[0], 3, 7))
try:
    pow(values[1], -1, 7)
except TypeError:
    print("TypeError")
