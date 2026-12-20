def check(body):
    print((1, 2) in body, (2, 3) in body, (0, 0) not in body)


positions = [None] * 3
positions[0] = (1, 2)
positions[2] = (2, 3)
check(positions)
check(tuple(positions))
