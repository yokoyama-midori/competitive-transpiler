t = True
f = False
print(t + t, t * 3, t - 1, f * 5, t // 1, -t, ~t, t & f, t | f, t ^ t, t << 2, t + 0.5)
print(sum([True, False, True, True]), abs(t), abs(f), min(t, f), max(t, f))
print(int(t), float(t), str(t), bool(1), bool(0), t == 1, f == 0, t > f)
n = 0
for flag in [True, False, True]:
    n += flag
print(n)
