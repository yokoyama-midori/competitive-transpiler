from itertools import groupby

s = "aabbbc"
for k, g in groupby(s):
    print(k, len(list(g)), end="; ")
print()
print([(k, sum(1 for _ in g)) for k, g in groupby("aaabccdd")])
print([(k, list(g)) for k, g in groupby([1, 1, 2, 3, 3, 3])])
print([(k, list(g)) for k, g in groupby([1, 3, 5, 2, 4, 7], key=lambda x: x % 2)])
print([(k, list(g)) for k, g in groupby(sorted(["bb", "a", "cc", "d"], key=len), key=len)])
print(list(groupby([])), [k for k, _ in groupby([5, 5, 6, 5])])
runs = []
for k, g in groupby([1, 1, 0, 0, 0, 1]):
    runs.append((k, len(list(g))))
print(runs, max(len(list(g)) for _, g in groupby("aabbbbc")))
