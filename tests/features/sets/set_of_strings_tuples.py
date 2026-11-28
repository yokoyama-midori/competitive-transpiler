words = "the cat and the hat and the bat".split()
uniq = set(words)
print(sorted(uniq), len(uniq))
pairs = set()
for i in range(3):
    for j in range(3):
        if i != j:
            pairs.add((min(i, j), max(i, j)))
print(sorted(pairs))
print(sorted(set("mississippi")), len(set("mississippi")), "".join(sorted(set("banana"))))
print(set([1, 2, 2, 3]) == {3, 2, 1}, set() == set(), len(set(range(10))), len(set([])))
