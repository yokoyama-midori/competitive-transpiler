from collections import defaultdict

neg = defaultdict(lambda: -1)
neg["a"] = 5
print(neg["a"], neg["b"], len(neg), dict(neg))
memo = defaultdict(lambda: -1)
for i in range(3):
    memo[i] = memo[i - 1] + 1
print(sorted(memo.items()))
nested = defaultdict(lambda: defaultdict(int))
nested["x"]["y"] += 2
nested["x"]["z"] += 1
nested["w"]["y"] += 5
print(sorted((k, sorted(v.items())) for k, v in nested.items()))
lists = defaultdict(lambda: [0, 0])
lists["a"][1] += 3
print(lists["a"], lists["b"], len(lists))
n = 4
filled = defaultdict(lambda: [0] * n)
filled[1][2] = 9
print(filled[1], filled[2])
f = defaultdict(lambda: 1.5)
print(f["q"], f["q"] + 1)
c = neg.copy()
c["zzz"] += 1
print(c["zzz"], len(c), len(neg))
