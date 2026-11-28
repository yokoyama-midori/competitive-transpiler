a = [(2, "x"), (1, "y"), (2, "a"), (1, "b")]
a.sort(key=lambda t: t[0])
print(a)
a.sort(key=lambda t: t[1], reverse=True)
print(a)
b = ["bb", "a", "ccc", "dd"]
b.sort(key=len)
print(b)
b.sort(key=lambda s: -len(s))
print(b)
idx = list(range(5))
val = [30, 10, 50, 20, 40]
idx.sort(key=lambda i: val[i])
print(idx)
idx.sort(key=lambda i: val[i], reverse=True)
print(idx)
intervals = [[3, 5], [1, 2], [2, 9], [1, 1]]
intervals.sort(key=lambda x: (x[0], x[1]))
print(intervals)
words = ["b", "a"]
words.sort(key=None)
print(words)
