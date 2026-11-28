log: list[str] = []


def t(tag):
    log.append(tag)
    return True


def f(tag):
    log.append(tag)
    return False


r1 = f("a") and t("b")
r2 = t("c") or f("d")
r3 = t("e") and t("f") or f("g")
r4 = f("h") or f("i") or t("j")
r5 = not f("k") and t("l")
print(r1, r2, r3, r4, r5)
print(log)
x = 0
print(x != 0 and 10 // x > 1, x == 0 or 10 // x > 1)
items: list[int] = []
print(len(items) > 0 and items[0] > 5, len(items) == 0 or items[0] > 5)
