for a in [True, False]:
    for b in [True, False]:
        for c in [True, False]:
            print(a, b, c, not a and b or c, a or b and c, not (a or b) and c, a and not b or not c)
