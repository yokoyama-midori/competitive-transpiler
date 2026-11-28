# 入れ子の関数が、外側の関数と同じ名前の局所変数（引数を含む）を持つとき、外側の変数は、別々の値（int と bool）として扱われる
def solve(n, m, a, b):
    ops = []
    param = (n, m, a, b)
    ans = 0

    def f(ans, param):
        n, m, a, b = param
        if n <= 3:
            ans = a * 10 + b
            return (True, ans, param)
        ops.append(("+", b * (n // m)))
        param = (n - 1, m, b, a + 1)
        return (False, ans, param)

    while True:
        b, ans, param = f(ans, param)
        if b:
            break
    for op, val in ops[::-1]:
        if op == "+":
            ans = ans + val
        else:
            ans = max(ans, val)
    print(ans, b, param)


solve(5, 7, 2, 3)
solve(9, 2, 1, 4)
