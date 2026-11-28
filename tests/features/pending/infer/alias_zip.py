# 期待する失敗: 変換エラー
a = []
b = []
for x, y in zip([a], [b]):
    x.append(1.5)
    y.append("s")
print(a, b)
