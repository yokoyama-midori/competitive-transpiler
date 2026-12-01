def show(start, stop, step):
    print([x for x in range(start, stop, step)[::-1]])
    print([x for x in range(start, stop, step)[1:-1:2]])
    print([x for x in range(start, stop, step)[-2::-3]])
    print([x for x in range(start, stop, step)[100:-100:-2]])


show(0, 10, 1)
show(15, -5, -3)
show(2, 2, 1)
show(-9, 8, 4)
print([x for x in range(12)[::-2]])
print([x for x in range(2, 12)[2:9:3]])
print([x for x in range(12)[::1000000000000000000]])
log = []


def mark(name, value):
    log.append(name)
    return value


for x in range(mark('start', 0), mark('stop', 7), mark('step', 2))[mark('lower', 1):mark('upper', 4):mark('stride', -1)]:
    print(x)
print(log)
for x in range(9)[::-1]:
    if x == 6:
        break
else:
    print('unexpected')
print(x)
for x in range(0)[::-1]:
    print('unexpected')
else:
    print('empty')
print([x for x in reversed(range(2, 12, 3))])
print([x for x in reversed(range(10, -2, -4))])
print([x for x in range(-9223372036854775807, 9223372036854775807, 2)[-4::2]])
print([x for x in range(-9223372036854775807, 9223372036854775807, 9223372036854775807)[::-1]])
