import queue
from queue import PriorityQueue, SimpleQueue


def drain(q):
    out = []
    while not q.empty():
        out.append(q.get())
    return out


def drain_str(q):
    out = []
    while not q.empty():
        out.append(q.get())
    return out


def fill(q, items):
    for x in items:
        q.put(x)


def fill_str(q, items):
    for x in items:
        q.put(x)


class Scheduler:
    def __init__(self):
        self.jobs = queue.PriorityQueue()
        self.log = queue.Queue()

    def add(self, priority, name):
        self.jobs.put((priority, name))
        self.log.put("added " + name)

    def run(self):
        done = []
        while not self.jobs.empty():
            p, name = self.jobs.get()
            done.append(name)
            self.log.put("ran " + name)
        return done


s = Scheduler()
s.add(3, "c")
s.add(1, "a")
s.add(2, "b")
print(s.run(), drain_str(s.log))

ints = queue.Queue()
words = queue.Queue()
fill(ints, [3, 1, 2])
fill_str(words, ["x", "y"])
print(drain(ints), drain_str(words))

heap = PriorityQueue()
for x in [5, 2, 8, 1]:
    heap.put(x)
out = []
while not heap.empty():
    out.append(heap.get())
print(out, heap.qsize(), heap.maxsize)

simple = SimpleQueue()
simple.put(1.5)
simple.put(2.5)
print(simple.get(), simple.qsize(), simple.empty())

lifo = queue.LifoQueue(maxsize=3)
for c in "abc":
    lifo.put(c)
out2 = []
print(lifo.full(), lifo.maxsize)
while not lifo.empty():
    out2.append(lifo.get())
print(out2, lifo.full())

jobs = queue.Queue()
for i in range(3):
    jobs.put(i)
while not jobs.empty():
    jobs.get()
    jobs.task_done()
jobs.join()
print("joined", jobs.qsize())
