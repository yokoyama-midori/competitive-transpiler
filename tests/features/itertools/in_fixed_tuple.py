# 可変長の tuple（permutations の結果）と、固定長の tuple の比較
from itertools import permutations

perms = list(permutations([1, 2, 3], 2))
print((1, 2) in perms, perms[0] == (1, 2), (3, 3) in perms)
