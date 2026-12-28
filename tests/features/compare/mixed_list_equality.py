flags = [[False, True], [True]]
counts = [[0, 1], [1]]
print(flags == counts, counts != flags)
counts[1][0] = 2
print(flags != counts, counts == flags)
print([0, 1] == [False], [True] == [True, False])
print([1, 2] == [1.0, 2.0], [1.5] != [1])
print([9007199254740993] == [9007199254740992.0])
