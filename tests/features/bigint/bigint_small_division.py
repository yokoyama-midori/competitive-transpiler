# Transpiler option: --int-overflow=promote
# 変換のオプション: --int-overflow=promote

values = [0, 1, -1, 7, -7, (1 << 62) - 1, -(1 << 62),
          1 << 62, -(1 << 62) - 1, (1 << 127) + 19, -((1 << 127) + 19)]
divisors = [1, -1, 2, -2, 3, -3, (1 << 62) - 1, -(1 << 62),
            1 << 62, -(1 << 62) - 1, (1 << 127) + 3]
for value in values:
    for divisor in divisors:
        quotient = value // divisor
        remainder = value % divisor
        pair = divmod(value, divisor)
        compound = value
        compound //= divisor
        numbers = [value]
        numbers[0] %= divisor
        print(value, divisor, quotient, remainder, pair, compound, numbers[0])

for op in (0, 1, 2):
    try:
        if op == 0:
            result = 17 // op
        elif op == 1:
            result = 17 % (op - 1)
        else:
            result = divmod(17, op - 2)
        print(result)
    except ZeroDivisionError:
        print('zero division')
