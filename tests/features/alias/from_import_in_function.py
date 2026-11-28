def main():
    from sys import stdin
    input = stdin.readline
    n = int(input())
    a = list(map(int, input().split()))

    def read_pair():
        x, y = map(int, input().split())
        return x + y

    print(n, sum(a), read_pair())


main()
