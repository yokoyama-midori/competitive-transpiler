# A new list assigned to a row whose element type is Optional[list[union]]
dp = [None] * 2
dp[0] = [0] * 2
dp[1] = [0] + list("ab")
print(dp)
