for v in [0, 1, 5, 255, -5, -255, 1000000]:
    print(bin(v), oct(v), hex(v), bin(v).count("1"), len(bin(v)) - 2)
