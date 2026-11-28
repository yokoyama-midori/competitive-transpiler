# set の基本操作。反復順は CPython と異なるため、順序に依存する出力は sorted を通す
s = {3, 1, 2}
s.add(5)
s.add(3)
s.discard(100)
s.remove(1)
print(sorted(s), len(s), 2 in s, 1 in s, 1 not in s)
t = set([2, 3, 4, 4])
print(sorted(s | t), sorted(s & t), sorted(s - t), sorted(s ^ t))
print(sorted(s.union(t)), sorted(s.intersection(t)), sorted(s.difference(t)), sorted(s.symmetric_difference(t)))
print({1, 2} <= {1, 2, 3}, {1, 2, 3} >= {1, 2}, {1, 2} < {1, 2}, {1, 2} == {2, 1}, {1} != {2})
print({1, 2}.issubset({1, 2, 3}), {1, 2, 3}.issuperset({4}))
u = set()
for i in range(5):
    u.add(i % 3)
print(sorted(u), len(u))
e: set[str] = set()
print(e, len(e), bool(e), bool(u))
w = {x * x for x in range(5)}
print(sorted(w))
v = set("hello")
print(sorted(v), sorted(set(["b", "a"])))
x = {1, 2, 3}
x.update([3, 4, 5])
x |= {9}
print(sorted(x), x.pop() in {1, 2, 3, 4, 5, 9}, len(x))
y = x.copy()
y.clear()
print(len(x), len(y))
print(sum({1, 2, 3}), max({4, 8, 6}), min({4, 8, 6}), sorted({3, 1}, reverse=True), any({0, 1}), all({0, 1}))
for item in sorted({"b", "a"}):
    print(item)
seen = set()
dups = []
for n in [1, 2, 1, 3, 2, 4]:
    if n in seen:
        dups.append(n)
    seen.add(n)
print(dups, sorted(seen))
pairs = {(1, 2), (2, 1), (1, 2)}
print(len(pairs), (1, 2) in pairs, (3, 3) in pairs)
