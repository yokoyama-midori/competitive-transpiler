# Transpiler option: --bigint
values = [2, 1, -3, 0]
print(sorted(values, reverse=1))
print(sorted(values, key=abs, reverse=0))
values.sort(reverse=-1)
print(values)
values.sort(key=abs, reverse=2)
print(values)
