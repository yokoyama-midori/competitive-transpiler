# Transpiler option: --bigint
# Integers exceeding 64 bits. With promote, results match
# CPython.
from itertools import accumulate

print(list(accumulate([1 << 62, 1 << 62])))
