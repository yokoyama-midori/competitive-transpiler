# 期待する失敗: 変換エラー
# range の比較（CPython の test_range 由来）。range は、同じ数列を作るもの同士でだけ等しい
print(range(2) == [0, 1], range(3) == range(3), range(0) == range(5, 5), range(3) == range(0, 3, 1))
print(range(0, 10, 3) == range(0, 12, 3), range(1, 3) != range(1, 4), range(2) == (0, 1), range(2) == 1)
