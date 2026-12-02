def choose(n):
    if n == 0:
        return 1
    return (1, 2)

for n in range(2):
    x = choose(n)
    print(x in [0, 1, 2], x not in [0, 1, 2])
    print(x in (0, 1, 2), x not in (0, 1, 2))
    print(x in {0, 1, 2}, x not in {0, 1, 2})
    print(x in {0: 'a', 1: 'b'}, x not in {0: 'a', 1: 'b'})
