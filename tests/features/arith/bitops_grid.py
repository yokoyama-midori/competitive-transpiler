vals = [-8, -5, -1, 0, 1, 5, 12, 255]
for a in vals:
    for b in vals:
        print(a, b, a & b, a | b, a ^ b)
for a in vals:
    print(a, ~a, a << 0, a << 1, a << 5, a >> 0, a >> 1, a >> 3)
