n = 255
m = -42
print(f"{n:d} {n:5d}| {n:<5d}| {n:^7d}| {n:05d} {m:05d} {m:+d} {n:+d} {n: d}")
print(f"{n:x} {n:X} {n:#x} {n:#X} {n:o} {n:#o} {n:b} {n:#b} {n:08b} {m:b} {m:#x}")
print(f"{1234567:,} {-1234567:,} {123:,} {1234567:_} {1234567:,d} {12345678:>12,}")
print(f"{n:*^9} {n:_<6d} {n:->6}")
print(f"{n:.2f} {n:e} {n:%}")
print(f"{True:d} {False:5d}| {True} {True:>6}|")
k = 10**15
print(f"{k:,} {k:20,d}")
print(format(n, "x"), format(n, ">6"), format(n), format(3.5, ".3f"), format("s", "^5") + "|")
