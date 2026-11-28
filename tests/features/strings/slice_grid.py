s = "abcdef"
idx = [-8, -6, -3, -1, 0, 1, 3, 5, 6, 9]
for a in idx:
    for b in idx:
        print(a, b, f"{s[a:b]!r}")
for a in idx:
    print(a, f"{s[a:]!r}", f"{s[:a]!r}")
for k in [1, 2, 3, -1, -2, -3, 10, -10]:
    print(k, f"{s[::k]!r}", f"{s[1::k]!r}", f"{s[:4:k]!r}", f"{s[4:1:k]!r}", f"{s[-1:-5:k]!r}")
print(f"{s[:]!r}", f"{''[:]!r}", f"{''[::-1]!r}", f"{s[3:3]!r}")
