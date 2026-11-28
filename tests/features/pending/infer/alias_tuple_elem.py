# 期待する失敗: 変換エラー
a = []
t = (a, 1)
t[0].append("x")
print(a, t)
