# 期待する失敗: 出力の差
# 同じ関数を int と float で呼ぶ（変換器は、引数を float にそろえる）
add = lambda a, b: a + b
print(add(1, 2), add(1.5, 2.5))
