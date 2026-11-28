log = []


def f(tag, v):
    log.append(tag)
    return v


for i in range(f("n", 3)):
    log.append("body")
print(log)
log.clear()
for x in [f("a", 1), f("b", 2)]:
    log.append("body")
print(log)
