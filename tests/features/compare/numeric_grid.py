vals = [-2, -1, 0, 1, 2]
fvals = [-1.5, -0.0, 0.0, 0.5, 1.0, 2.0]
for a in vals:
    for b in fvals:
        print(a, b, a < b, a <= b, a == b, a != b, a > b, a >= b)
for a in fvals:
    for b in fvals:
        print(a, b, a < b, a <= b, a == b, a != b, a > b, a >= b)
for a in [True, False]:
    for b in vals:
        print(a, b, a < b, a <= b, a == b, a != b, a > b, a >= b)
