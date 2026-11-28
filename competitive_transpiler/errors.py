"""コンパイルエラーと警告。"""

from __future__ import annotations


class CompileError(Exception):
    """変換できないコード、または型が決まらないコード。"""

    def __init__(self, message: str, lineno: int | None = None):
        super().__init__(message)
        self.message = message
        self.lineno = lineno

    def format(self, filename: str = "<source>") -> str:
        where = f"{filename}:{self.lineno}" if self.lineno else filename
        return f"{where}: error: {self.message}"


class Diagnostics:
    """警告の収集先。"""

    def __init__(self) -> None:
        self.warnings: list[tuple[int | None, str]] = []

    def warn(self, message: str, lineno: int | None = None) -> None:
        item = (lineno, message)
        if item not in self.warnings:
            self.warnings.append(item)
