# 組み込み関数 hash（tuple のハッシュは、同じ値なら同じになる）
print(hash((1, 2)) == hash((1, 2)), hash("a") == hash("a"), hash(5))
