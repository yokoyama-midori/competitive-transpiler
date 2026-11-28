"""長い実行の進み具合を、標準エラー出力に表示する（結果の出力は、標準出力のまま）。

端末なら 1 行を書き換え、端末でなければ（ファイルやパイプへ出すとき）、約 10% ごとに 1 行ずつ出す。
"""

from __future__ import annotations

import sys
import threading
import time


class Progress:
    def __init__(self, total: int, label: str) -> None:
        self.total = total
        self.label = label
        self.done = 0
        self.bad = 0
        self.t0 = time.perf_counter()
        self.lock = threading.Lock()
        self.tty = sys.stderr.isatty()
        self.step = max(1, total // 10)

    def tick(self, bad: bool = False) -> None:
        """1 件終わるごとに呼ぶ。bad は、失敗（または変換できなかった）件。スレッドから呼んでよい。"""
        with self.lock:
            self.done += 1
            self.bad += bad
            if self.tty or self.done % self.step == 0 or self.done == self.total:
                self.show()

    def report(self, text: str) -> None:
        """進み具合の行とは別に、メッセージ（失敗の内容など）を、すぐ表示する。"""
        with self.lock:
            sys.stderr.write(("\n" if self.tty else "") + text + "\n")
            sys.stderr.flush()

    def show(self) -> None:
        el = time.perf_counter() - self.t0
        eta = el / self.done * (self.total - self.done) if self.done else 0.0
        line = (f"[{self.label}] {self.done}/{self.total} ({100 * self.done // self.total}%)"
                f"  経過 {el:.0f} 秒  残り約 {eta:.0f} 秒  失敗 {self.bad}")
        if self.tty:
            sys.stderr.write("\r" + line + ("\n" if self.done == self.total else ""))
        else:
            sys.stderr.write(line + "\n")
        sys.stderr.flush()
