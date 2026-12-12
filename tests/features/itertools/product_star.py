# itertools.product(*lists) with a runtime-determined number of iterables
from itertools import product

lists = [[1, 2], [3], [4, 5]]
print(list(product(*lists)))
print(sorted(sum(c) for c in product(*lists)))
for exps in product(*[range(2), range(3)]):
    print(exps)
rows = [[0, 1], [0, 1], [0, 1]]
print(len(list(product(*rows))), max(sum(r) for r in product(*rows)))
