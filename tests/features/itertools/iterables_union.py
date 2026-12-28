# itertools helpers that only rearrange elements when their iterable
# arguments are a union of iterable types or contain union rows.
import itertools
import sys

xs = [1, 2, 3]
if len(sys.argv) > 1:
    xs = (1, 2, 3)
print(list(itertools.zip_longest(xs, [4], fillvalue=0)))
print(list(itertools.compress(xs, [1, 0, 1])))
print(list(itertools.chain(xs, [4])))
print(list(itertools.chain.from_iterable([xs, [5]])))
print(list(itertools.chain(*[xs, [5]])))
print(list(itertools.pairwise(xs)))

rows = [[1], [2]]
if len(sys.argv) > 1:
    rows = list(zip(*rows))
print(list(itertools.chain.from_iterable(rows)))
print(list(itertools.chain(*rows)))

mixed = [[1, 2], ["a", "b"]]
print(list(itertools.chain.from_iterable(mixed)))
print(list(itertools.chain(*mixed)))
