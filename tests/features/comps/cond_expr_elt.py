print(["even" if x % 2 == 0 else "odd" for x in range(4)])
print([x if x > 1 else 0 for x in range(4)], [(x, "p") if x > 0 else (0, "z") for x in range(3)])
print([abs(x) for x in [-1, 2, -3]], [max(x, 2) for x in range(5)], [min(x, y) for x in range(3) for y in range(2)])
print([[x, y] if x < y else [y, x] for x in range(3) for y in range(3) if x != y])
