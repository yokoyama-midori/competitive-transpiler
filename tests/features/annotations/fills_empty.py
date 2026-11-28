a: list[str] = []
b = [a]
b[0].append("x")
print(a, b)


def collect(out: list[str], n: int) -> None:
    for i in range(n):
        out.append(str(i))


rows: list[list[str]] = [[], []]
collect(rows[0], 3)
print(rows)
names: dict[str, list[float]] = {}
names.setdefault("k", []).append(1.5)
print(names)


def make() -> list[tuple[int, str]]:
    return []


pairs = make()
print(pairs, len(pairs))
