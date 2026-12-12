# Compare ranges by the sequence they produce, not their constructor arguments.
lo = range(4)
print(lo == range(0, 4), range(1, 10, 2) == range(1, 11, 2), range(0, 0) == range(7, 7, -3))
print(range(9, 10) == range(9, 8, -4), lo != range(5))
print(range(3, 12, 3) != range(3, 12, 2), range(8, 0, -2) == range(8, 0, -2))
print(range(6) == [0, 1, 2, 3, 4, 5], range(6) == (0, 1, 2, 3, 4, 5), range(5) == -1)
