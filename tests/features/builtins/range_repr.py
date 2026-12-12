# Display start and stop even for empty ranges; omit a unit step.
whole = range(9)
print(repr(whole), str(range(2, 8, 2)), repr(range(8, 2, -3)))
print([range(6, 1, -2)], (range(11), "x"), {"r": range(3)})
print(range(3, 3), f"{range(whole.start, whole.stop, 2)}", repr(range(-2, -9, -2)))
