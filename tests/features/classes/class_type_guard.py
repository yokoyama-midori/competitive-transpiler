class Item:
    def __init__(self, value):
        self.value = value


def read(value):
    if value.__class__ == Item:
        return value.value
    else:
        return value + 1


def matches(value):
    return Item is value.__class__


print(read(Item(7)), read(3))
print(matches(Item(5)), matches(2))
