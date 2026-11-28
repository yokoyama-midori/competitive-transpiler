for v in [0, 1, 2, 5, 255, 256, 10**12, -1, -5, -256]:
    print(v, v.bit_length(), v.bit_count())
n = 37
print(n.bit_length() + 1, (n - 1).bit_count())
