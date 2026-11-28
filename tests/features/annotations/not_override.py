def show(x: float) -> float:
    print(x)
    return x


def half(n: int) -> int:
    return n / 2


def maybe_none(flag: bool) -> int:
    if flag:
        return 1
    return None


v: float = 1
w: int = 2.5
print(show(1), half(7), maybe_none(True), maybe_none(False))
print(v, w)
