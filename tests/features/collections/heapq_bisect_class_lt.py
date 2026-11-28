# __lt__ を定義したクラスのオブジェクトを、heapq の各関数と、bisect に渡す（要素の比較は、クラスの __lt__ を使う）
import bisect
import heapq


class Task:
    def __init__(self, prio, name):
        self.prio = prio
        self.name = name

    def __lt__(self, other):
        return self.prio < other.prio


def show(items):
    print([(t.prio, t.name) for t in items])


tasks = [Task(p, n) for p, n in [(5, "e"), (2, "b"), (9, "i"), (1, "a"), (7, "g")]]
heapq.heapify(tasks)
print(tasks[0].prio, tasks[0].name)
out = heapq.heappushpop(tasks, Task(3, "c"))
print(out.prio, out.name)
out = heapq.heapreplace(tasks, Task(0, "z"))
print(out.prio, out.name)
heapq.heappush(tasks, Task(4, "d"))
order = []
while tasks:
    t = heapq.heappop(tasks)
    order.append((t.prio, t.name))
print(order)

sorted_tasks = [Task(p, n) for p, n in [(1, "a"), (3, "c"), (5, "e"), (7, "g")]]
print(bisect.bisect_left(sorted_tasks, Task(5, "x")), bisect.bisect_right(sorted_tasks, Task(5, "x")), bisect.bisect(sorted_tasks, Task(0, "x")))
bisect.insort(sorted_tasks, Task(4, "d"))
bisect.insort_left(sorted_tasks, Task(6, "f"))
show(sorted_tasks)
