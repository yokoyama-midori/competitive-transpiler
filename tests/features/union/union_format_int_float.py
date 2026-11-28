# int と float が混在する値（要素ごとに型が違う）の書式指定
dp = [0] * 4
dp[1] = 5
dp[2] /= 4
dp[3] = 2.5
for x in dp:
    print("{:.3f}".format(x), f"{x:8.2f}|", format(x, ".1f"), f"{x:>6}")
print(f"{dp[1]:d}", f"{dp[0]:5d}")
