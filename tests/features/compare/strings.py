words = ["", "a", "A", "ab", "abc", "b", "B", "a b", "10", "9", "z"]
for a in words:
    for b in words:
        print(f"{a!r} {b!r}", a < b, a <= b, a == b, a != b, a > b, a >= b)
