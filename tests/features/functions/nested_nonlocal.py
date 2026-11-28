# nonlocal で、外側の変数を書き換える
def count_evens(xs):
    cnt = 0
    last = -1

    def visit(x):
        nonlocal cnt, last
        if x % 2 == 0:
            cnt += 1
            last = x

    for x in xs:
        visit(x)
    return cnt, last


print(count_evens([1, 2, 3, 4, 5]), count_evens([1, 3]))


def make_total(values):
    total = 0

    def add_all():
        nonlocal total
        for v in values:
            total += v

    add_all()
    add_all()
    return total


print(make_total([1, 2, 3]))
