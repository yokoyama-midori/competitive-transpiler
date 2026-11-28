# ユニオン型の変数を、属性へ代入する: 属性の型が広がると、代入元のユニオン型の変数（空のリストを含む）にも戻る
class Graph:
    def __init__(self, g):
        if isinstance(g, int):
            g = [[] for _ in range(g)]
        self.n = len(g)
        self.g = g

    def add(self, u, v):
        self.g[u].append((v, 1))


a = Graph(3)
a.add(0, 1)
a.add(2, 0)
print(a.g, a.n)
b = Graph([[(5, 6)], []])
b.add(1, 0)
print(b.g, b.n)
