class Reduce:
    op = min

    def apply(self, a, b):
        return self.op(a, b)

r = Reduce()
print(r.apply(7, 3), r.op(2, 5), Reduce.op(8, 4))
Reduce.op = max
print(r.apply(7, 3), r.op(2, 5), Reduce.op(8, 4))

class Other(Reduce):
    op = min

o = Other()
print(o.apply(7, 3), o.op(2, 5), Other.op(8, 4))
log = []
def get_instance():
    log.append('instance')
    return r

def argument(name, value):
    log.append(name)
    return value

print(get_instance().op(argument('left', 8), argument('right', 3)), log)
previous = r.op
Reduce.op = min
print(previous(8, 3), r.op(8, 3))
class Shadow:
    op = min

    def update(self):
        self.op = max

first = Shadow()
second = Shadow()
print(first.op(8, 3), second.op(8, 3))
Shadow.op = max
print(first.op(8, 3), second.op(8, 3))
first.update()
Shadow.op = min
print(first.op(8, 3), second.op(8, 3))
