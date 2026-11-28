s = {1}
s.update([2, 3])
s.update({3, 4})
s.update(range(5, 8))
s.update([])
print(sorted(s))
t = set()
t.update("abc")
t.update(["d"])
print(sorted(t))
s |= {100}
print(sorted(s))
s &= {1, 2, 100, 999}
print(sorted(s))
s -= {1}
s ^= {2, 7}
print(sorted(s))
