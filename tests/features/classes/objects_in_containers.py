class Task:
    def __init__(self, name, priority):
        self.name = name
        self.priority = priority
        self.done = False

    def finish(self):
        self.done = True


tasks = [Task("c", 3), Task("a", 1), Task("b", 2), Task("d", 1)]
tasks.sort(key=lambda t: (t.priority, t.name))
print([t.name for t in tasks])
by_name = {t.name: t for t in tasks}
by_name["b"].finish()
tasks[0].finish()
print([t.done for t in tasks], sum(1 for t in tasks if t.done))
groups = {}
for t in tasks:
    groups.setdefault(t.priority, []).append(t)
print({k: [x.name for x in v] for k, v in sorted(groups.items())})
best = max(tasks, key=lambda t: t.priority)
print(best.name, best is tasks[-1], [t.priority for t in reversed(tasks)])
