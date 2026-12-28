# Truthiness of user-defined classes in conditions, and/or expressions, and unions.
class Flag:
    def __init__(self, value):
        self.value = value

    def __bool__(self):
        return self.value


class Sized:
    def __init__(self, items):
        self.items = items

    def __len__(self):
        return len(self.items)


class Both:
    def __init__(self, flag, length):
        self.flag = flag
        self.length = length

    def __bool__(self):
        return self.flag

    def __len__(self):
        return self.length


class Plain:
    def __init__(self, value):
        self.value = value


def describe_flag(x):
    if x:
        return "yes"
    return "no"


def describe_not_flag(x):
    if not x:
        return "no"
    return "yes"


def describe_sized(x):
    return "yes" if x else "no"


def describe_both(x):
    return "yes" if x else "no"


def describe_flag_union(x):
    if not x:
        return "no"
    return "yes"


def describe_sized_union(x):
    if x:
        return "yes"
    return "no"


def describe_plain_union(x):
    if not x:
        return "no"
    return "yes"


def pick_flag(flag, x):
    if flag:
        return x
    return 0


def pick_sized(flag, x):
    if flag:
        return x
    return 0


def pick_plain(flag, x):
    if flag:
        return x
    return 0


f0 = Flag(False)
f1 = Flag(True)
s0 = Sized([])
s1 = Sized([1, 2])
b0 = Both(False, 3)
b1 = Both(True, 0)
p = Plain(7)

print(bool(f0), bool(f1), bool(s0), bool(s1), bool(b0), bool(b1))
print(describe_flag(f0), describe_flag(f1), describe_flag(None))
print(describe_not_flag(f0), describe_not_flag(f1), describe_not_flag(None))
print(describe_sized(s0), describe_sized(s1))
print(describe_both(b0), describe_both(b1))
print((f0 or f1).value, (f1 or f0).value, (f1 and f0).value, (f0 and f1).value)
print((s0 or s1).items, (s1 and s0).items)
print((b0 or b1).flag, (b1 and b0).flag)
print((None or f1).value, (f0 or None) is None, (f1 and None) is None)
print((p and p).value, (None or p).value, (p or None) is p)

u = pick_flag(True, f0)
v = pick_flag(False, f0)
w = pick_sized(True, s0)
y = pick_sized(True, s1)
z = pick_plain(True, p)
q = pick_plain(False, p)
print(bool(u), bool(v), bool(w), bool(y), bool(z), bool(q))
print(describe_flag_union(u), describe_flag_union(v), describe_flag_union(pick_flag(True, f1)))
print(describe_sized_union(w), describe_sized_union(y), describe_sized_union(pick_sized(False, s1)))
print(describe_plain_union(z), describe_plain_union(q))
r1 = pick_flag(True, f0) or pick_flag(True, f1)
r2 = pick_flag(True, f1) and pick_flag(True, f0)
print(bool(r1), bool(r2))
