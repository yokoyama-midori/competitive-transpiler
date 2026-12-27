# Transpiler option: --bigint
# Integers exceeding 64 bits. With promote, results match
# CPython.
x = 10 ** 10
print(x * x)
