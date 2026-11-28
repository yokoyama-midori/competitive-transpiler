from collections import defaultdict

pairs = defaultdict(dict)
pairs["a"][1] = 2
pairs["a"][3] = 4
pairs["b"][5] = 6
print(sorted(pairs["a"].items()), len(pairs), pairs["c"], len(pairs))
cnt = defaultdict(int)
cnt[(1, 2)] += 3
cnt[(1, 2)] += 4
print(cnt[(1, 2)], cnt[(9, 9)])
x = defaultdict(int)
x["k"] += 1
y = x.copy()
y["k"] += 5
y["m"] += 1
print(x["k"], y["k"], len(x), len(y), y)
