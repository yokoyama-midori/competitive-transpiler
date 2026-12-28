# A definition in a branch with a statically known condition exists only
# when that branch is taken.
online = __file__ != "/nonexistent/problem.py"
if not online:
    def input():
        return "offline"
print(input())
