# 期待する失敗: 変換エラー
n = 5
a = []
b = a if n > 0 else []
b.append("s")
print(a, b)
