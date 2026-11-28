# dict と set は、キーが規則的でも（素数の倍数、2 の冪の倍数、連番）、挿入順を保ち、削除と再挿入でも整合する
from collections import Counter, defaultdict

d = {}
for i in range(1, 60001):
    d[i * 85229] = i
print(len(d), d[85229 * 777], sum(d.values()), list(d)[:3], list(d)[-1])

s = set(i * 65536 for i in range(50000))
print(len(s), 65536 * 49999 in s, 65536 * 50000 in s, 1 in s)

# 削除と再挿入: 順序は、再挿入の順になる
e = {}
for i in range(100):
    e[i] = i
for i in range(0, 100, 2):
    del e[i]
for i in range(0, 100, 4):
    e[i] = -i
print(len(e), list(e.items())[:4], list(e.items())[-4:])

# ほとんどを削除してから、また入れる（再構築）
f = {}
for i in range(20000):
    f[i * 7919] = i
for i in range(20000):
    if i % 1000:
        del f[i * 7919]
print(len(f), list(f.items())[:3])
for i in range(30000, 30010):
    f[i * 7919] = i
print(len(f), list(f.values()), f.get(5 * 7919, -1), f.get(1000 * 7919, -1))

# 負の数、大きな値、tuple と str のキー
g = {}
for i in range(-5, 5):
    g[i * (1 << 40)] = i
g2 = {(1, 2): "t", (3, 4): "u"}
g3 = {"key": "v", "other": "w"}
print(len(g), g[-5 * (1 << 40)], g[4 * (1 << 40)], g2[(1, 2)], g2[(3, 4)], (2, 1) in g2, g3["key"], "none" in g3)

# popitem、setdefault、defaultdict、Counter
h = {}
for i in range(10):
    h.setdefault(i * 1000003, []).append(i)
print(h.popitem(), len(h), list(h)[-1])
dd = defaultdict(int)
for i in range(1000):
    dd[(i * 31) % 97] += i
print(len(dd), dd[0], dd[96], sorted(dd.items())[:3])
c = Counter(i % 13 for i in range(1000))
print(c.most_common(3), c[0], c[99])
