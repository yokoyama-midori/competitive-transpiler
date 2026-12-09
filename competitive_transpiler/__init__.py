"""competitive_transpiler: transpiles a statically typable subset of Python to a single C++17 file."""

from .errors import CompileError
from .compiler import compile_source, compile_file

__all__ = ["CompileError", "compile_source", "compile_file"]
