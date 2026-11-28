# 同じ名前の変数が、str の値と、int の値に使われる（値の流れが別なら、別の変数）。int の値に、str を掛ける複合代入
a = '456'
a *= 3
print(a)

a = 3
a *= '789'
print(a)

b = 2
b *= 'ab'
b += 'c'
print(b)
