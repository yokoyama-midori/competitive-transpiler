"""queue: Queue, LifoQueue, PriorityQueue, SimpleQueue (single-threaded use only). C++ implementation: runtime/45_queue.h (rt::BasicQueue).

The type is `TQueue` (kind: fifo, lifo, priority). Available methods are put, put_nowait, get, get_nowait, empty, qsize, full, task_done, join, and the maxsize attribute
(iteration, indexing, len, and truthiness are unavailable). block/timeout arguments and catching queue.Empty/queue.Full are not supported.
Operations that would wait for another thread (get on an empty Queue, put on a full Queue, join with unfinished work) raise RuntimeError instead of blocking
(there are no threads, so waiting would do nothing). Calling task_done more times than put raises ValueError."""

from __future__ import annotations

from ..types import BOTTOM, TQueue
from .registry import INT_KIND, LIBS, P

LIBS.module("queue", runtime=("45_queue",))

for cls, kind in (("Queue", "fifo"), ("LifoQueue", "lifo"), ("PriorityQueue", "priority")):
    LIBS.func(f"queue.{cls}", [P("maxsize", INT_KIND, "")], TQueue(BOTTOM, kind), "{result_ctype}({maxsize})")
LIBS.func("queue.SimpleQueue", [], TQueue(BOTTOM, "fifo"), "{result_ctype}()")
