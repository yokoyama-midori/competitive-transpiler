# A shared container stays shared through optional aliases.
def choose(flag):
    lower = [1, 2, 3]
    upper = [4, 5, 6]
    best_list = None
    best_value = None
    for i in range(3):
        if flag:
            best_list = lower
            best_value = 1
        else:
            best_list = upper
            best_value = 2
    best_list[0] = best_value
    print(lower, upper)

choose(True)
choose(False)
