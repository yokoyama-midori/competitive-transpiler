# 要素に int と float が混在する deque（要素ごとに、int か float かが決まる）
from collections import deque

f = deque([1.5, 2.5])
f.append(3)
print(f)
