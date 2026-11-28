from fractions import Fraction

# Fraction を呼び出さず、map に関数として渡すだけの形
xs = list(map(Fraction, ["1/3", "2/3", "5/4"]))
print(xs)
print(sum(xs))
print(max(xs), min(xs))
