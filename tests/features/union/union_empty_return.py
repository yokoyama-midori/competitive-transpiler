def make_value(empty):
    return set() if empty else 1


values = [make_value(False), make_value(True), {"a"}]
for value in values:
    print(value)
