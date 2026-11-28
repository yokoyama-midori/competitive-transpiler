# 浮動小数点数のリテラルが、float の範囲を超えると inf になる
import math
x = 1e309
print(x, -1e309, math.isinf(x), math.isinf(1e309), x > 1e308)
print(1e308 * 10 == x)
