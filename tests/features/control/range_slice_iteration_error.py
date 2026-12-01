log = []


def mark(name, value):
    log.append(name)
    return value


try:
    for x in range(mark('start', 0), mark('stop', 5), mark('step', 0))[mark('slice', 1):]:
        print(x)
except ValueError as e:
    print(type(e).__name__, str(e), log)
log.clear()
try:
    for x in range(mark('start', 5))[mark('lower', 0):mark('upper', 3):mark('slice_step', 0)]:
        print(x)
except ValueError as e:
    print(type(e).__name__, str(e), log)
log.clear()
maybe = None
for value in [0]:
    if value:
        maybe = value
try:
    for x in range(mark('first', maybe), mark('second', 5))[::-1]:
        print(x)
except TypeError as e:
    print(type(e).__name__, str(e), log)
