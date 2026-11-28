s = {1, 2, 3}
t = s
s |= {4}
print(sorted(s), sorted(t))
s &= {1, 2, 4}
print(sorted(s), sorted(t))
s -= {1}
print(sorted(s), sorted(t))
s ^= {2, 9}
print(sorted(s), sorted(t))
s = s | {100}
print(sorted(s), sorted(t))
