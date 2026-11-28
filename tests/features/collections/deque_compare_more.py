# deque の比較（==、!=）: 空の deque([])、list を要素にもつ deque、あとから要素が決まる deque
from collections import deque
a = deque([1, 2, 3])
b = deque([1, 2, 3])
c = deque([])
print(a == b, a != b, a != c, c == deque([]), c != deque([]))
q = deque([[1, 2], [3, 4]])
print(q != deque([]), q == deque([[1, 2], [3, 4]]), q != deque([[1, 2]]))
e = deque([])
e.append("x")
print(e != deque([]), e == deque(["x"]))
