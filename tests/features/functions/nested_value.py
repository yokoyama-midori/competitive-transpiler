# 入れ子の関数を、key= や map に渡す。入れ子の入れ子も使う
def process(xs, k):
    def key(x):
        return (x % k, -x)

    def twice(x):
        def inner(y):
            return y + 1

        return inner(x) * 2

    return sorted(xs, key=key), list(map(twice, xs)), max(xs, key=key)


print(process([5, 3, 8, 1, 9, 4], 3))
