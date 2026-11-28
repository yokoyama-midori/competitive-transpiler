def f_int(x: int) -> int:
    return x + 1


def f_float(x: float) -> float:
    return x * 2


def f_str(x: str) -> str:
    return x + "!"


def f_bool(x: bool) -> bool:
    return not x


def f_list(x: list[int]) -> list[int]:
    return [v * 2 for v in x]


def f_dict(x: dict[str, int]) -> int:
    return sum(x.values())


def f_set(x: set[str]) -> int:
    return len(x)


def f_tuple(x: tuple[int, str]) -> str:
    return x[1] * x[0]


def f_nested(x: list[list[int]]) -> int:
    return sum([sum(r) for r in x])


def f_dict_list(x: dict[str, list[int]]) -> int:
    return sum([len(v) for v in x.values()])


def f_none(x: int) -> None:
    print("none", x)


def infer_only(a, b, c):
    return [a, b, c]


print(f_int(1), f_float(2.5), f_str("a"), f_bool(True), f_list([1, 2]), f_dict({"a": 1, "b": 2}))
print(f_set({"x", "y"}), f_tuple((3, "ab")), f_nested([[1, 2], [3]]), f_dict_list({"k": [1, 2, 3], "j": []}))
f_none(5)
print(infer_only(1, 2, 3), infer_only(4, 5, 6))
