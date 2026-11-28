# 期待する失敗: 変換エラー
a = []
d = {"k": a}
d["k"].append("x")
print(a, d)
