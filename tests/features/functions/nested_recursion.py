# 入れ子の関数の再帰（外側の変数を使う）と、相互再帰
import sys

sys.setrecursionlimit(10000)


def tree_depth(n, edges):
    adj = [[] for _ in range(n)]
    for a, b in edges:
        adj[a].append(b)
        adj[b].append(a)
    best = 0

    def dfs(v, parent, depth):
        nonlocal best
        best = max(best, depth)
        for to in adj[v]:
            if to != parent:
                dfs(to, v, depth + 1)

    dfs(0, -1, 0)
    return best


print(tree_depth(6, [(0, 1), (1, 2), (1, 3), (3, 4), (0, 5)]))


def parity(n):
    def is_even(k):
        return True if k == 0 else is_odd(k - 1)

    def is_odd(k):
        return False if k == 0 else is_even(k - 1)

    return is_even(n), is_odd(n)


print(parity(10), parity(7))


def fib_memo(n):
    memo = {}

    def fib(k):
        if k < 2:
            return k
        if k not in memo:
            memo[k] = fib(k - 1) + fib(k - 2)
        return memo[k]

    return fib(n)


print(fib_memo(30))
