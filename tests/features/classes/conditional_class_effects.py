state = []


def record(value):
    state.append(value)
    return value


CHOOSE = True
state.append(1)
if CHOOSE:
    class Picked:
        value = record(2)
else:
    class Other:
        value = record(99)
state.append(3)
print(Picked.value, state)
