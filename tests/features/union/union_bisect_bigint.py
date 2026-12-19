# Transpiler option: --int-overflow=promote
# bisect compares arbitrary-precision ints and floats exactly.
import bisect

values = [10**30 + 1, 10**30 + 2, 10**30 + 3]
x = float(10**30 + 2)
print(bisect.bisect_left(values, x), bisect.bisect_right(values, x))

mixed = [10**30 + 1, 10**30 + 2.5, 10**30 + 4]
for flag in (True, False):
    key = 10**30 + 2 if flag else float(10**30 + 2)
    print(
        bisect.bisect_left(mixed, key),
        bisect.bisect_right(mixed, key),
    )
bisect.insort(mixed, 10**30 + 3)
print(mixed)
