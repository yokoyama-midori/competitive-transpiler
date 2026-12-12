# Sparse ranges near the integer limit should not overflow during length calculation or iteration.
import sys
top = sys.maxsize
print(len(range(top, 0, -top)), len(range(1, top, top - 3)))
for v in range(2, top, top // 4):
    print(v)
print(len(range(7, 7 + 10 ** 18, 10 ** 18 - 1)), len(range(0, 2 ** 62, 2 ** 61)))
print(len(range(9, 9)), len(range(11, 0, -4)), len(range(-3, -3, -7)))
for v in range(top - 9, top, 4):
    print(v)
