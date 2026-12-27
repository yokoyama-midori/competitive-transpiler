# min/max with several positional arguments and key=
import operator

print(min(3, 1, 2, key=lambda x: -x), max(3, 1, 2, key=lambda x: -x))
print(min(5, 3, 7, key=lambda x: 0), max(5, 3, 7, key=lambda x: 0))
print(min((1, "a"), (1, "b"), key=lambda t: t[0]))
print(max((1, "a"), (1, "b"), key=lambda t: t[0]))
print(min(3, 2.5, key=lambda x: -x), max(3, 2.5, key=lambda x: -x))

log = []


def argument(x):
    log.append(("arg", x))
    return (x,)


print(min(argument(2), argument(1), argument(3), key=operator.itemgetter(0)))
print(log)

log.clear()
print(max(argument(2), argument(1), argument(3), key=lambda x: (log.append(("apply", x[0])), x[0])[1]))
print(log)
