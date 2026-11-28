words = ["pear", "fig", "banana", "kiwi", "plum"]
print(min(words, key=len), max(words, key=len))
print(min(words, key=lambda w: w[-1]), max(words, key=lambda w: w[-1]))
pts = [(3, 4), (1, 1), (-5, 0)]
print(min(pts, key=lambda p: p[0] ** 2 + p[1] ** 2), max(pts, key=lambda p: abs(p[0])))
X = [5, 9, 2, 9, 1]
print(max(range(5), key=lambda i: X[i]), min(range(5), key=lambda i: X[i]))
d = {"a": 2, "b": 7, "c": 7}
print(max(d, key=lambda k: d[k]), min(d, key=lambda k: d[k]))
