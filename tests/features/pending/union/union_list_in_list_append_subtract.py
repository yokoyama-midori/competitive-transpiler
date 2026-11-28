# 期待する失敗: ビルド失敗
# [1, [], 1] のように、int と list が混在する list の、list の要素を、あとで int の演算に使う（要素の型が未確定の arm が void になる）
d = {}
d["a"] = [1, [], 1]
d["a"][1].append(7)
d["a"][1].append(9)
n, lst, c = d["a"]
print(lst[1] - lst[0] - 1, n, c)
