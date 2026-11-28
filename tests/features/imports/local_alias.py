import sys


def read_ints():
    input = sys.stdin.readline
    return list(map(int, input().split()))


def read_word():
    input = sys.stdin.readline
    return input().strip()


def main():
    readline = sys.stdin.readline
    n = int(readline())
    a = read_ints()
    w = read_word()
    print(n, a, w)


if __name__ == "__main__":
    main()
