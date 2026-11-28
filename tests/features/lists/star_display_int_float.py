# int と float が混在する list（星付きの展開を含む）は、要素ごとに型を保つ
a = [1, 2, 3]
c = [1.5, *a]
print(c)
