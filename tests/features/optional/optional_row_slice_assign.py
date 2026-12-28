# Slice assignment through a row held in an Optional[list[int]]
dp = [None] * 2
dp[0] = [1, 2]
dp[1] = [3]
dp[0][:] = [5, 6]
print(dp)
