d = {"x": 1, "y": 2, "z": 3}
for k in d:
    print(k, d[k], end="; ")
print()
for k, v in d.items():
    print(k, v, end="; ")
print()
for v in d.values():
    print(v, end=" ")
print()
for k in d.keys():
    print(k, end=" ")
print()
print(sorted(d), sorted(d.items(), reverse=True), sorted(d.values(), reverse=True))
for i, k in enumerate(d):
    print(i, k, end="; ")
print()
for (a, b), v in zip(d.items(), d.values()):
    print(a, b, v, end="; ")
print()
for k, v in zip(d, d.values()):
    print(k, v, end="; ")
print()
keys = list(d)
vals = list(d.values())
print(keys, vals)
total = 0
for k in d:
    total += d[k]
print(total, sum(d.values()), max(d), min(d), max(d.values()), min(d.items()))
