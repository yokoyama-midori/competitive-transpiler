# Transpiler option: --bigint
values = [1, 2, 3, 4, 5]
print(len(values).bit_length(), len(values).bit_count())
print((1 << 100).bit_length(), ((1 << 100) + 3).bit_count())
