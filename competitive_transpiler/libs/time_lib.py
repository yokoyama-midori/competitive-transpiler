"""time: elapsed time and sleep."""

from __future__ import annotations

from ..types import FLOAT, INT, NONE
from .registry import LIBS, NUM_KIND, P

LIBS.module("time")

for name in ("time", "perf_counter", "monotonic"):
    LIBS.func(f"time.{name}", [], FLOAT, "rt::Now()")
LIBS.func("time.process_time", [], FLOAT, "rt::CpuTime()")
for name in ("time_ns", "perf_counter_ns", "monotonic_ns"):
    LIBS.func(f"time.{name}", [], INT, "rt::NowNs()")
LIBS.func("time.sleep", [P("secs", NUM_KIND)], NONE, "rt::Sleep({secs})")
