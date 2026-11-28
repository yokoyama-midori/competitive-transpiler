class Matrix:
    def __init__(self, rows):
        self.rows = rows
        self.n = len(rows)

    def mul(self, other):
        n = self.n
        res = [[0] * n for _ in range(n)]
        for i in range(n):
            for j in range(n):
                s = 0
                for k in range(n):
                    s += self.rows[i][k] * other.rows[k][j]
                res[i][j] = s % 1000
        return Matrix(res)

    def power(self, e):
        result = Matrix([[int(i == j) for j in range(self.n)] for i in range(self.n)])
        base = self
        while e:
            if e & 1:
                result = result.mul(base)
            base = base.mul(base)
            e >>= 1
        return result


fib = Matrix([[1, 1], [1, 0]])
print(fib.power(10).rows, fib.power(50).rows[0][1])
