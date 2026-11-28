n = 6
used = bytearray(n)
used[2] = 1
used[3] ^= 1
used[3] ^= 1
used[4] += 5
print(len(used), used[2], used[3], used[4], sum(used), max(used), list(used))
res = bytearray()
for c in "hello":
    res.append(ord(c))
res.extend([33, 33])
res.insert(0, 72)
print(len(res), res[0], res[-1], list(res), res.decode(), res.hex())
print(res.pop(), res.pop(0), res.count(108), res.index(111), 108 in res, 5 in res)
res.remove(108)
res.reverse()
print(list(res), res.decode("ascii"))
b = bytearray(b"abc")
c = bytearray([1, 2, 3])
d = bytearray("xyz", "ascii")
e = bytearray(x * 2 for x in range(4))
print(list(b), list(c), list(d), list(e), b == bytearray(b"abc"), b != c)
f = b + c
g = c * 2
h = f[1:4]
print(list(f), list(g), list(h), len(h))
rows = [bytearray(3) for _ in range(2)]
rows[1][2] = 9
print([list(r) for r in rows], [sum(r) for r in rows])


def mark(grid, i, v):
    grid[i] = v


m = bytearray(4)
mark(m, 1, 7)
alias = m
alias[0] = 1
cp = m.copy()
cp[3] = 5
print(list(m), list(cp), bool(m), bool(bytearray()))
big = bytearray(1000000)
big[999999] = 255
print(len(big), sum(big), big.count(0))
for i, v in enumerate(bytearray(b"ab")):
    print(i, v)
m.clear()
print(len(m), sorted(bytearray(b"cab")))
