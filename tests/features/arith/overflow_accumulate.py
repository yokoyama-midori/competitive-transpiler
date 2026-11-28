# 変換のオプション: --int-overflow=promote
# 64 ビットを超える整数。promote では、CPython と同じ結果になる
from itertools import accumulate

print(list(accumulate([1 << 62, 1 << 62])))
