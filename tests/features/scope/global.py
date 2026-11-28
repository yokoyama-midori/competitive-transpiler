# モジュールの変数。関数から読めて、global 宣言があれば書ける
counter = 0
items: list[int] = []


def bump(k):
    global counter
    counter += k
    items.append(counter)
    return counter


bump(1)
bump(2)
print(counter, items)
LIMIT = 10


def over(x):
    return x > LIMIT


print(over(5), over(50))


def local_shadow():
    counter = 100
    return counter


print(local_shadow(), counter)
