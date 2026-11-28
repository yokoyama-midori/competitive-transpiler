"""queue: Queue、LifoQueue、PriorityQueue、SimpleQueue（スレッドを使わない使い方のみ）。C++ の実装は runtime/45_queue.h（rt::BasicQueue）。

型は `TQueue`（kind: fifo、lifo、priority）。使えるメソッドは、put、put_nowait、get、get_nowait、empty、qsize、full、task_done、join と、属性 maxsize だけ
（反復、添字、len、真偽値の判定は、Queue にない）。block と timeout の引数、queue.Empty と queue.Full の捕捉は、未対応。
別のスレッドを待つ操作（空の Queue の get、満杯の Queue の put、未完了の仕事がある join）は、待ち続ける代わりに、RuntimeError にする
（スレッドがないので、待っても、何も起きない）。task_done を、put の回数より多く呼ぶと、ValueError。
"""

from __future__ import annotations

from ..types import BOTTOM, TQueue
from .registry import INT_KIND, LIBS, P

LIBS.module("queue", runtime=("45_queue",))

for cls, kind in (("Queue", "fifo"), ("LifoQueue", "lifo"), ("PriorityQueue", "priority")):
    LIBS.func(f"queue.{cls}", [P("maxsize", INT_KIND, "")], TQueue(BOTTOM, kind), "{result_ctype}({maxsize})")
LIBS.func("queue.SimpleQueue", [], TQueue(BOTTOM, "fifo"), "{result_ctype}()")
