keys = [1, "a", 2, "b"]
d = {}
for k in keys:
    d[k] = str(k) * 2
print(d)
print(1 in d, "a" in d, 3 in d)
s = set(keys)
print(len(s), sorted(s, key=str))
