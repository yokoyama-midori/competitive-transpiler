n = 1500
g = [[(i * j) % 10 for j in range(n)] for i in range(n)]
t = 0
for i in range(n):
    for j in range(n):
        t += g[i][j]
print(t)
dp = [[0] * (n + 1) for _ in range(n + 1)]
for i in range(1, n + 1):
    for j in range(1, n + 1):
        dp[i][j] = max(dp[i - 1][j], dp[i][j - 1]) + (g[i - 1][j - 1] == 3)
print(dp[n][n])
