# 期待する失敗: 変換エラー
# if / else のブロックの中で定義した関数を、添字への代入の添字の中で呼ぶと、入れ子の関数とみなされる
# （同じ関数を、代入先の外で呼ぶ形や、モジュール直下で定義する形は、変換できる）
n = 2
if n == 0:
    print("zero")
else:
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            x = parent[x]
        return x

    parent[find(0)] = find(1)
    print(parent)
