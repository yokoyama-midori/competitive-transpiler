from typing import List, Tuple


def f(a: List[int]) -> Tuple[int, int]:
    return a[0], len(a)


print(f([4, 5, 6]))
