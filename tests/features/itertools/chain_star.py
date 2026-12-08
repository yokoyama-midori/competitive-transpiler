import itertools

xs = [[1, 2], [3], [4, 5]]
print(list(itertools.chain(*xs)))
print(list(itertools.chain(*(range(i) for i in range(3)))))
