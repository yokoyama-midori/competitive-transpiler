e_list: list[int] = []
e_dict: dict[str, int] = {}
e_set: set[int] = set()
for v in [0, 1, -1, 100]:
    print("int", v, bool(v), not v, "T" if v else "F")
for v in [0.0, 0.5, -0.0, 2.0]:
    print("float", v, bool(v), not v, "T" if v else "F")
for v in ["", "a", " ", "0"]:
    print("str", f"{v!r}", bool(v), not v, "T" if v else "F")
for v in [e_list, [0], [1, 2]]:
    print("list", v, bool(v), not v, "T" if v else "F")
for v in [e_dict, {"a": 1}]:
    print("dict", v, bool(v), not v, "T" if v else "F")
for v in [e_set, {0}]:
    print("set", v, bool(v), not v, "T" if v else "F")
for v in [True, False]:
    print("bool", v, bool(v), not v, "T" if v else "F")
print("tuple", bool(()), bool((0,)), not (), not (0,), bool((0, 0)))
print("none", bool(None), not None)
if "text":
    print("str cond")
if [0]:
    print("list cond")
if 0.1:
    print("float cond")
if not "":
    print("empty str falsy")
