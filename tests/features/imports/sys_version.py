# sys.version / sys.version_info / sys.hexversion, pinned to CPython 3.12.2.
import sys
from sys import version_info, hexversion

print(version_info[0], version_info[1], version_info[3], version_info[4])
print(version_info[:2] == (3, 12), version_info >= (3, 9), version_info < (3, 13))
print(sys.version_info[0] < 3, sys.version_info < (3,))
major, minor, *rest = sys.version_info
print(major, minor, len(rest))
print(len(sys.version_info))
print(hexversion >> 16 == 0x030C, hexversion >= 0x030C0000, hexversion < 0x030D0000)
print(sys.version.startswith("3.12."))
print(sys.version_info == (3, 12, version_info[2], "final", 0))
print(sys.version_info[:1] == (3,), bool(sys.version_info))
