import io
import sys
from pprint import pprint, pp

buf = io.StringIO()
pprint({"a": list(range(30)), "b": [1]}, stream=buf)
pprint([1, 2, 3], buf)
print(buf.getvalue())
pprint({"d": 1, "a": 2})
pp({"d": 1, "a": 2})
pp({"d": list(range(30)), "a": [2]}, width=40)
pprint("to stderr", stream=sys.stderr)
pprint([1, 2], stream=sys.stdout)
r = pprint([9])
print(r)
