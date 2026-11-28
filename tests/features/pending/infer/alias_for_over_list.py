# 期待する失敗: 変換エラー
a = []
for lst in [a]:
    lst.append("x")
print(a)
