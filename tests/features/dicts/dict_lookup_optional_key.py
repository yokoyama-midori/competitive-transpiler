# A lookup with an Optional key treats None as a key that is not present.
def pick(flag):
    if flag:
        return 10
    return None


d = {10: "ten", 20: "twenty"}
for flag in [True, False, True]:
    k = pick(flag)
    print(d.get(k), d.get(k, "none"))

print(d.pop(pick(True), "missing"), d.pop(pick(False), "missing"))
print(d)
try:
    d.pop(pick(False))
except KeyError as e:
    print("KeyError", e.args[0])
