# zip(*rows) where a row variable can hold lists and tuples, the outer
# iterable can be a list or a tuple, and row elements can be a union.
import sys

rows = [[1, 2, 3], [4, 5, 6]]
if len(sys.argv) > 1:
    rows = list(zip(*rows))
print(list(zip(*rows)))

outer = [[1, 2], [3, 4]]
if len(sys.argv) > 1:
    outer = ([5, 6], [7, 8])
print(list(zip(*outer)))

col = [1, 2]
col[0] = 1.5
print(list(zip(*[col, [3, 4]])))

print(list(zip(*[[1, 2], ["a", "b"]])))
