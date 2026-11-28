from math import gcd

try:
    import pypyjit

    pypyjit.set_param("max_unroll_recursion=-1")
except ModuleNotFoundError:
    pass

try:
    from math import lcm
except ImportError:
    lcm = lambda a, b: a // gcd(a, b) * b

try:
    import competitive_transpiler_no_such_module as np

    use_module = True
except ImportError:
    use_module = False

try:
    from competitive_transpiler_no_such_tools import trange
except Exception:
    trange = range

try:
    import heapq
except:
    heapq = None
else:
    ready = True
finally:
    done = True

print(lcm(4, 6), use_module, list(trange(3)), ready, done)
