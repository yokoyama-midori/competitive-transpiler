# operator モジュール（itemgetter、add、mul など）
import operator
from itertools import accumulate

pairs = [(2, "b"), (1, "z"), (3, "a")]
print(sorted(pairs, key=operator.itemgetter(1)), sorted(pairs, key=operator.itemgetter(0)))
print(list(accumulate([1, 2, 3, 4], operator.mul)), operator.add(2, 3))
