# 期待する失敗: 変換エラー
# 変換器の現在のエラー: deque はスライスできません
from collections import deque

q = deque([1, 2, 3])
print(q[1:])
