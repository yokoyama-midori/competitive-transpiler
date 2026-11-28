words = ["banana", "Apple", "cherry", "date", "fig"]
print(sorted(words, key=lambda w: len(w)))
print(sorted(words, key=lambda w: w.lower()))
print(sorted(words, key=lambda w: (len(w), w)), sorted(words, key=len, reverse=True))
pairs = [(3, "c"), (1, "z"), (2, "a"), (1, "b")]
print(sorted(pairs, key=lambda p: p[0]))
print(sorted(pairs, key=lambda p: p[1], reverse=True))
print(sorted(pairs, key=lambda p: (-p[0], p[1])))
d = {"a": 3, "b": 1, "c": 2, "d": 3}
print(sorted(d.items(), key=lambda kv: kv[1], reverse=True))
print(sorted(d, key=lambda k: d[k]))
print(sorted([5, -3, 2, -8], key=abs), sorted([5, -3, 2, -8], key=lambda x: -x))
nums = [3, 1, 2]
print(sorted(nums, key=None), sorted(nums, key=lambda x: x % 2))
print(sorted([1.5, -2.5, 0.5], key=lambda x: abs(x)))
