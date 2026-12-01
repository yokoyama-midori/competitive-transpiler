# 期待する失敗: 出力の差
# map と filter は一度だけ消費できるイテレータだが、変換器はリストとして扱う。同じ値から2回取り出すと結果が変わる
m = map(int, "1 2 3 4".split())
print(list(zip(m, m)))
print(list(m))

f = filter(lambda x: x % 2 == 0, [1, 2, 3, 4])
print(list(f))
print(list(f))
