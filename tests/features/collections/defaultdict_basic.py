from collections import defaultdict

d = defaultdict(int)
for w in "abracadabra":
    d[w] += 1
print(d["a"], d["b"], d["z"], len(d))
print(sorted(d.items()))
print(dict(d))
print(d)

g = defaultdict(list)
for i, w in enumerate(["x", "y", "x", "z", "y", "x"]):
    g[w].append(i)
print(g["x"], g["y"], g["q"], len(g))
print(g)
for k in sorted(g):
    print(k, g[k], len(g[k]))

s = defaultdict(set)
s["a"].add(1)
s["a"].add(1)
s["b"].add(2)
print(sorted(s.items()), "c" in s, s["c"], "c" in s)

f = defaultdict(float)
f["x"] += 1.5
print(f["x"], f["y"], f)

n = defaultdict(str)
n[1] += "ab"
print(n[1], repr(n[2]), n)
