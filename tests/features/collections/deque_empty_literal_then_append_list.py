# 期待する失敗: ビルド失敗
# 空の deque([]) に、あとから list を追加する（要素の型を、int と仮定して出力する）
from collections import deque
q = deque([])
q.append([0, 5])
q.append([1, 6])
while q:
    a, b = q.popleft()
    print(a, b)
