# %d and %f formatting with numeric union values, including values
# passed together in a tuple.


def number(flag):
    if flag:
        return 5
    return 2.5


for flag in [True, False]:
    x = number(flag)
    print("%d" % x, "%f" % x)
    print("%d|%f|%.2f|%5d|%-6.1f" % (x, x, x, x, x))

for x in [5, 2.5]:
    print("%d %f" % (x, x))
