a = [5, 2, 8, 2, 9, 1, 5, 5]
b = sorted(a)
c = sorted(a, reverse=True)
print(a, b, c)
a.sort()
print(a)
a.sort(reverse=True)
print(a)
words = ["banana", "apple", "cherry", "apple", "Banana", "", "b"]
print(sorted(words), sorted(words, reverse=True))
fl = [2.5, -1.0, 0.0, 3.25, -0.5]
print(sorted(fl), sorted(fl, reverse=True))
ts = [(2, "b"), (1, "z"), (2, "a"), (1, "a"), (3, "c")]
print(sorted(ts), sorted(ts, reverse=True))
ls = [[2, 1], [1], [1, 2], [], [1, 1]]
print(sorted(ls))
bs = [True, False, True]
print(sorted(bs))
nested = [3, 1, 2]
s1 = sorted(nested)
s1.append(0)
print(nested, s1)
big = [(i * 7919) % 1009 for i in range(50)]
print(sorted(big)[:10], sorted(big, reverse=True)[:10])
single = [1]
single.sort()
e: list[int] = []
e.sort()
print(single, e, sorted(e))
