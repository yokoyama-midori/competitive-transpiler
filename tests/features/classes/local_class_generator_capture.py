class Sequence:
    def values(self, start):
        state = [start]

        class Cursor:
            def __init__(self, step):
                self.step = step

            @property
            def next(self):
                state[0] += self.step
                return state[0]

        def cursors():
            yield Cursor(1)
            yield Cursor(2)

        for cursor in cursors():
            yield cursor.next


sequence = Sequence()
a = sequence.values(10)
b = sequence.values(100)
print(next(a), next(b), next(a), next(b))
