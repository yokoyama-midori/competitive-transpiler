# int と float が混在する list の連結は、float にそろえて実行できる（int の要素の表示は float になるため、float の要素だけ表示する）
NEG = float("-inf")
K = 3
a = [0] + [NEG] * K
print(len(a), a[1], a[0] < 1, a[0] + 0.5)
b = [2.5] + [1] * 2
print(len(b), b[0], b[1] + 0.25)
