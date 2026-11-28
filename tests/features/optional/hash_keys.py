s = {None, 3, 3}
print(len(s), None in s, 3 in s, 4 in s)
d = {None: "n", 2: "two"}
print(d[None], d[2], d.get(None), d.get(5), len(d))
seen = set()
for t in [(1, 2), None, (1, 2), None]:
    seen.add(t)
print(len(seen), (1, 2) in seen, None in seen)
cnt = {}
for key in [None, 1, None, 1, 1]:
    cnt[key] = cnt.get(key, 0) + 1
print(cnt[None], cnt[1])
