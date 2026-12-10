"""types: the GeneratorType and FunctionType names are recognized in isinstance/type() checks (see infer.py)."""

from __future__ import annotations

from ..types import CLASS_REF
from .registry import LIBS

LIBS.module("types", "types.GeneratorType", "types.FunctionType")
LIBS.const("types.GeneratorType", CLASS_REF, 'rt::ClassRef{"types.GeneratorType"}')
LIBS.const("types.FunctionType", CLASS_REF, 'rt::ClassRef{"function"}')
