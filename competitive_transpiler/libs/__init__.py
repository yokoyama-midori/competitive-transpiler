"""Functionality modules for the standard library (the registry is registry.py). Imported modules register themselves."""

from . import memoryview_lib  # noqa: F401
from . import array_lib, datetime_lib, decimal_lib, file_lib, io_lib, fractions_lib, heapq_lib, math_lib, os_lib, pprint_lib, queue_lib, random_lib, re_lib, slice_lib, string_lib, sys_lib, time_lib, types_lib  # noqa: F401
from .registry import LIBS

__all__ = ["LIBS"]
