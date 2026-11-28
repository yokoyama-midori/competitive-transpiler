def main():
    n = 5
    limit = 3

    def gen():
        c = 0
        for i in range(n):
            if i >= limit:
                return
            c += i
            yield c

    print(list(gen()))
    n = 2
    print(list(gen()))


main()
