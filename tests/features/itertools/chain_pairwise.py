from itertools import chain, pairwise
import itertools

print(list(chain([1, 2], [3], [])), list(chain("ab", "c")), list(chain([1.5], [2.5])))
print(list(chain.from_iterable([[1, 2], [3]])), list(itertools.chain.from_iterable(["ab", "cd"])))
print(sum(chain([1], [2, 3])), sorted(chain({3, 1}, [2])))
rows = [[1, 2], [3, 4]]
print(list(chain.from_iterable(rows)), max(chain.from_iterable(rows)))
print(list(pairwise([1, 2, 4, 7])), list(pairwise("abc")), list(pairwise([1])))
print([b - a for a, b in pairwise([1, 4, 9, 16])])
