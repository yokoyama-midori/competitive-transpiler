INF = 10**9
dp = [[INF] * 3 for _ in range(2)]
print(dp[0][0] is INF, dp[1][2] is INF)
print(dp[0][1] is not INF)
