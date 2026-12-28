# Element types learned while updating a union container arm apply to the original.
def f(flag):
    u = {"a"} if flag else ["a"]
    u.add(("x",))
    print(sorted(map(str, u)))

f(True)
