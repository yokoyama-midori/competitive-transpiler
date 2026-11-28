# 関数やクラスを、map、reduce、sorted の key などに、値として渡す: ライブラリの型と関数、文字列のメソッド
import decimal
import functools
import math
from fractions import Fraction

print(list(map(decimal.Decimal, "1.5 2.25".split())))
print(list(map(Fraction, [1, 2, 3])), list(map(bytes, [[65, 66], [67]])))
print(functools.reduce(math.gcd, [12, 18, 30], 0), functools.reduce(math.lcm, [2, 3, 4], 1))
print(list(map("-".join, [["a", "b"], ["c", "d", "e"]])), list(map(" ".join, [["x"], ["y", "z"]])))
print(list(map(str.upper, ["a", "b"])), list(map(len, ["aa", "b"])), sorted(["bb", "a", "ccc"], key=len))
