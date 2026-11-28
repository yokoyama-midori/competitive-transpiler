"""competitive_transpiler: 静的に型付けできる Python のサブセットを、単一ファイルの C++17 に変換する。"""

from .errors import CompileError
from .compiler import compile_source, compile_file

__all__ = ["CompileError", "compile_source", "compile_file"]
