# 期待する失敗: ビルド失敗
# list を要素にもつ deque を、空の deque([]) と比べる（空のリテラルの要素の型が、int と仮定される）
from collections import deque
queue = deque([[1, 2]])
while queue != deque([]):
    x, y = queue.popleft()
    print(x, y)
