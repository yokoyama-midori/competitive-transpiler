# Transpiler option: --bigint
# Integers exceeding 64 bits. With promote, results match
# CPython.
x = -(1 << 62) - (1 << 62)
print(x // -1)
