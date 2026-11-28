# 組み込み関数 max を accumulate の関数に渡す
from itertools import accumulate

print(list(accumulate([3, 1, 4, 1, 5], max)), list(accumulate([3, 1, 4, 1, 5], min)))
