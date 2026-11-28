from itertools import permutations
import itertools

print(list(permutations([1, 2, 3])))
print(list(permutations("abc", 2)), list(itertools.permutations([1, 2], r=1)))
print(len(list(permutations(range(5)))), list(permutations([1, 2, 3], 4)), list(permutations([], 0)))
for p in permutations([3, 1, 2]):
    a, b, c = p
    print(p, a * 100 + b * 10 + c, p[0], p[-1], len(p), p[1:])
best = max(permutations([4, 7, 1]), key=lambda p: p[0] * 3 + p[1] * 2 + p[2])
print(best, sorted(permutations([2, 1]))[0], min(permutations("ba")))
seen = set()
for p in permutations([1, 1, 2]):
    seen.add(p)
print(sorted(seen), tuple([1, 1, 2]) in [tuple(x) for x in seen])
print(sum(sum(p) for p in permutations([1, 2, 3])), list(map(sum, permutations([1, 2]))))
print(list(permutations([1.5, 2.5])), list(permutations([True, False]))[0])
