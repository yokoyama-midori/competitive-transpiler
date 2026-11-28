def count_up(n):
    for i in range(n):
        yield i


def squares(n):
    i = 0
    while i < n:
        yield i * i
        i += 1


for x in count_up(4):
    print(x)
print(list(squares(6)))
print(sum(squares(5)), max(squares(5)), min(squares(3)))
print(sorted(squares(4), reverse=True))
print(any(v > 10 for v in squares(5)), all(v < 100 for v in squares(5)))
print(len(list(count_up(0))))
