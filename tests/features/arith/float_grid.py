vals = [-2.5, -1.0, -0.5, 0.5, 1.0, 2.5, 7.25]
for a in vals:
    for b in vals:
        print(a, b, a + b, a - b, a * b, a / b, a // b, a % b)
for a in vals:
    print(abs(a) ** 2, abs(a) ** 0.5, abs(a) ** 1.5)
