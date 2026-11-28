# 入れ子の関数（外側の変数を使わない）
def solve(n):
    def square(x):
        return x * x

    def add(a, b):
        return a + b

    total = 0
    for i in range(n):
        total = add(total, square(i))
    return total


print(solve(5), solve(0))
