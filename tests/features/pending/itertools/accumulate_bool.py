# 期待する失敗: 出力の差
# bool の累積（CPython は、最初の要素だけ True のまま残す）
from itertools import accumulate

print(list(accumulate([True, False, True])))
