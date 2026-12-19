def update(flag):
    items = set() if flag else 0
    names = [] if flag else 1
    if flag:
        items.add("abc")
        names.append("xyz")
    print(items, names)


update(True)
update(False)
