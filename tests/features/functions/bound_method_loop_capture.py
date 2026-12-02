def test():
    all_lists = []
    for i in range(2):
        current = []
        all_lists.append(current)
        if i == 0:
            append = current.append
    append(7)
    print(all_lists)

test()
