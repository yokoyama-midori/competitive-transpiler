# itertools.product with union iterables, product(*x) with general
# iterables (sets, tuples, and union rows), and permutations/combinations
# of iterables whose elements may be lists or tuples.
import itertools
import sys

a = range(2)
if len(sys.argv) > 1:
    a = [0, 1]
b = [3, 4] if len(sys.argv) > 1 else (3, 4)
print(list(itertools.product(a, b)))
print(list(itertools.product(a, repeat=2)))

rows = [[1, 2], [3, 4]]
if len(sys.argv) > 1:
    rows = list(zip(*rows))
print(sorted(itertools.product(*rows)))

sets = [{1, 2}, {3}]
print(sorted(sum(c) for c in itertools.product(*sets)))
mixed = [[1, 2], ["a", "b"]]
print(list(itertools.product(*mixed)))
print(list(itertools.product(*[[1, 2], "ab"])))
print(list(itertools.product(*[[1], (2, 3)])))
print(list(itertools.permutations(rows, 2)))
print(list(itertools.combinations(rows, 2)))
print(list(itertools.combinations_with_replacement(rows, 2)))
p = [5, 6] if len(sys.argv) > 1 else (5, 6)
print(list(itertools.permutations(p, 2)))
print(list(itertools.combinations(p, 2)))
