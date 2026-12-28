# Counter.pop(key, None) keeps the Counter value type int
from collections import Counter

cc = Counter([0, 1, 1])
cc.pop(0, None)
print(cc.pop(1, 0), len(cc))
