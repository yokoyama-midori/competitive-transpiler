# int の list の要素に float を代入すると、list 全体が float にそろえられる（表示は float の要素だけ確認する）
n = 6
numerator = [n + k for k in range(3)]
denominator = [k + 1 for k in range(3)]
numerator[1] /= 2
denominator[2] /= 4
print(numerator[1], denominator[2], len(numerator), numerator[1] * 2)
xs = [1, 2, 3]
xs[0] = 0.5
print(xs[0], len(xs))
