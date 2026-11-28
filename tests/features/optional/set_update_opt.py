def check(n):
    if n % 2 == 0:
        return {n, n + 1}
    return None


def main():
    st = set()
    for i in range(4):
        r = check(i)
        if r is not None:
            st |= r
    print(sorted(st))
    path = None
    if len(st) > 3:
        path = [None]
    print(path == [None])
    print(path != [None])


main()
