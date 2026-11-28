n = 6
dp = [None] * n
dp[0] = 1
for i in range(2, n, 2):
    dp[i] = dp[i - 2] + 1
print(dp)
filled = [v for v in dp if v is not None]
print(filled, sum(filled), dp.count(None), dp[0] is None, dp[1] is None)
memo = [None] * 5
def fib(k):
    if k < 2:
        return k
    if memo[k] is not None:
        return memo[k]
    memo[k] = fib(k - 1) + fib(k - 2)
    return memo[k]
print(fib(4), memo)
grid = [[None] * 3 for _ in range(2)]
grid[1][2] = "x"
print(grid)
