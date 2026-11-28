xs = [1, 2, 3, 4, 5]
print(list(map(lambda x: x * 2, xs)), list(map(lambda x: x % 2 == 0, xs)))
print(list(map(lambda x: str(x) + "!", xs)), list(map(lambda x: x / 2, xs)))
print(list(map(lambda a, b: a * b, xs, [10, 20, 30])), list(map(lambda a, b: (a, b), "ab", [1, 2])))
print(list(map(int, "1 2 3".split())), list(map(str, xs)), list(map(float, ["1.5", "2"])))
print(list(map(len, ["a", "bb"])), list(map(abs, [-1, 2, -3])), list(map(ord, "ab")), list(map(chr, [97, 98])))
print(list(filter(lambda x: x > 2, xs)), list(filter(lambda s: s != "", ["a", "", "b"])))
print(list(filter(None, [0, 1, 2, 0, 3])), list(filter(None, ["", "x"])))
n = 10
print(sum(map(lambda x: x * n, xs)), max(map(lambda x: -x, xs)), sorted(map(lambda x: x % 3, xs)))
print([y for y in map(lambda x: x + 1, xs) if y > 3])
a, b = map(lambda s: int(s) - 1, "5 7".split())
print(a, b)
print(*map(lambda x: x * x, range(4)))


def sq(x):
    return x * x


print(list(map(sq, xs)), list(filter(sq, [0, 1])))
