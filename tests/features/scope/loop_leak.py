def last_square(n):
    for i in range(n):
        pass
    return i * i


def find_first(xs):
    for idx, v in enumerate(xs):
        if v > 2:
            break
    return idx, v


print(last_square(4), find_first([1, 2, 3, 4]), find_first([5]))
