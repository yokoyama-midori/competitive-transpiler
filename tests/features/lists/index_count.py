a = [1, 2, 3, 2, 1, 2]
print(a.index(1), a.index(2), a.index(3), a.count(1), a.count(2), a.count(9))
s = ["a", "b", "a"]
print(s.index("b"), s.count("a"), s.count(""))
nested = [[1], [2], [1]]
print(nested.index([2]), nested.count([1]))
t = [(1, 2), (3, 4)]
print(t.index((3, 4)), t.count((1, 2)))
f = [1.0, 2.0]
print(f.index(2.0), f.count(1.0), f.count(1))
