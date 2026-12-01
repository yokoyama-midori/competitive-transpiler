# 変換のオプション: --int-overflow=promote
big = 10 ** 30
print([x for x in range(-big, big, big // 3)[-4::-2]])
print([x for x in range(0, big)[-5::2]])
print([x for x in reversed(range(big - 3, big))])
print([x for x in range(5)[-big:big:big]])
