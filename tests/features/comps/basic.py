# 内包表記。変数は内側のスコープに閉じ、外側の同名変数に影響しない
sq = [i * i for i in range(6)]
ev = [i for i in range(10) if i % 2 == 0]
pairs = [(i, j) for i in range(3) for j in range(i)]
words = ["a", "bb", "ccc"]
lens = [len(w) for w in words]
up = [w.upper() for w in words if len(w) > 1]
mat = [[i * j for j in range(3)] for i in range(3)]
chars = [c for c in "hey"]
i = "shadow"
z = [i for i in range(3)]
print(sq, ev, pairs, lens, up, mat, chars, i, z)
print(sum(x * x for x in range(5)), max(len(w) for w in words), any(x > 3 for x in sq), all(x >= 0 for x in sq))
print(sum([x for x in range(5) if x % 2]))
flat = [x for row in mat for x in row]
print(flat)
n = 4
print([n * k for k in range(n)], [k for k in range(n) if k > n])
g = [[] for _ in range(3)]
g[0].append(5)
g[2].append(7)
g[2].append(8)
print(g)
