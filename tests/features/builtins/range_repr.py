# 期待する失敗: 変換エラー
# range の repr と str（CPython の test_range 由来）
r = range(1)
print(repr(r), range(2, 5), str(range(0, 10, 3)), repr(range(5, 0, -2)))
print([range(3)], (range(2), 1), {"k": range(1, 2)})
print(f"{range(4)}", str(range(0)), repr(range(0, 0)))
