"""Read-only one-dimensional memoryviews backed by bytes."""

from ..types import BOOL, BYTES, INT, NONE, STR, TList
from .registry import LIBS

LIBS.module("memoryview")
MEMORYVIEW = LIBS.opaque_type("memoryview", "rt::MemoryView")
LIBS.iterable(MEMORYVIEW, INT)
LIBS.method(MEMORYVIEW, "tobytes", [], BYTES, "rt::MemoryViewBytes({self})")
LIBS.method(MEMORYVIEW, "tolist", [], TList(INT), "rt::MemoryViewList({self})")
LIBS.method(MEMORYVIEW, "hex", [], STR, "rt::MemoryViewHex({self})")
LIBS.method(MEMORYVIEW, "release", [], NONE, "rt::MemoryViewRelease({self})")
LIBS.method(MEMORYVIEW, "toreadonly", [], MEMORYVIEW, "rt::MakeMemoryView({self})")
LIBS.attr(MEMORYVIEW, "readonly", BOOL, "rt::MemoryViewReadonly({self})")
LIBS.attr(MEMORYVIEW, "nbytes", INT, "rt::MemoryViewLen({self})")
LIBS.attr(MEMORYVIEW, "itemsize", INT, "rt::MemoryViewItemSize({self})")
LIBS.attr(MEMORYVIEW, "ndim", INT, "rt::MemoryViewItemSize({self})")
LIBS.attr(MEMORYVIEW, "format", STR, "rt::MemoryViewFormat({self})")
