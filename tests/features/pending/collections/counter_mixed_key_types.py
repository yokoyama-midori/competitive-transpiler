# 期待する失敗: 変換エラー
# キーの型が int と str の両方になる Counter（変換器は、キーの型を 1 つに決める）
from collections import Counter

d = Counter([3, 1, 3])
d["new"] = 4
print(d[3], d["new"], len(d))
