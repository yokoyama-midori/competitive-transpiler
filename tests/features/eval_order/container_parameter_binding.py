items = [1]
nested = [[2]]


def use_items(original, n):
    global items
    if n:
        use_items(original, n - 1)
    else:
        items = [7]
        original.append(3)
        print(original, items)


def use_element(original):
    nested[0] = [8]
    original.append(4)
    print(original, nested)


def reassign_parameter(original):
    original = [9]
    print(original)


def capture_parameter(original):
    def replace():
        nonlocal original
        original = [10]

    replace()
    print(original)


def clear_items():
    global items
    items = [11]
    return 0


use_items(items, 1)
use_items(items, clear_items())
use_element(nested[0])
reassign_parameter(items)
capture_parameter(items)
print(items, nested)
