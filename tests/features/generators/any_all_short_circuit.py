# any() stops consuming its iterable at the first truthy item and all()
# stops at the first falsy item; items after that point are not evaluated.
# A walrus target bound inside a generator expression in a function is
# local to that function, while one bound at module level keeps the last
# value it was evaluated with.
def probe(v):
    print("probe", v)
    return v


print(any(probe(v) > 4 for v in range(9)))
print(all(probe(v) < 3 for v in range(9)))
for target in [6, 8]:
    print(any(a + b == target for a in range(5) for b in range(5) if a != b))
print(all(n % 2 == 1 for n in range(1, 10, 2)))
words = ["red", "x", "bluegreen"]
print(any(len(w) == 1 for w in words), all(len(w) > 0 for w in words))
suits = [[1], [2, 3]]
print(any(len(row) > 1 for row in suits), all(row for row in suits))
print(any(c == "q" for c in "quiz"))


def search(limit):
    found = any((picked := len(word)) >= limit and picked < 8 for word in ["a", "pear", "oranges"])
    return found, picked


picked = 99
print(search(3), search(9), picked)
print("all", all((stop := n) < 4 for n in range(20)), stop)
