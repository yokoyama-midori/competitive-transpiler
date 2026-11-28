counter = 0
items: list[int] = []
total = 0.0
name = "x"
LIMIT = 10


def bump(k):
    global counter
    counter += k
    items.append(counter)
    return counter


def read_only():
    return counter * 2, LIMIT, name


def set_name(n):
    global name
    name = n


def local_shadow():
    counter = 100
    return counter


def use_total(x):
    global total
    total += x
    return total


def recursive_counter(n):
    global counter
    if n == 0:
        return
    counter += 1
    recursive_counter(n - 1)


bump(1)
bump(2)
print(counter, items, read_only())
set_name("new")
print(name, read_only())
print(local_shadow(), counter)
print(use_total(1.5), use_total(2), total)
recursive_counter(5)
print(counter)
items.append(-1)
print(items)
