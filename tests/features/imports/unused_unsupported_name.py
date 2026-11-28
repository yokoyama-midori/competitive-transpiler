# 対応しているモジュールから、未対応の名前を、インポートだけして使わない場合は、取り除いても、動作が変わらない
from collections import ChainMap, OrderedDict, defaultdict
from itertools import tee, accumulate

d = defaultdict(int)
d["a"] += 2
print(dict(d), list(accumulate([1, 2, 3])))
