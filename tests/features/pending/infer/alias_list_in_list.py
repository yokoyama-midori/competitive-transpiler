# 期待する失敗: 変換エラー
a = []
b = [a]
b[0].append("x")
print(a, b)
