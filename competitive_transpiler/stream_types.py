"""Shared text stream type checks for inference and code generation."""

from .libs.file_lib import FILE
from .libs.io_lib import STRINGIO
from .libs.sys_lib import TEXT_STREAM
from .types import BOTTOM, NONE, TUnion, Type, unopt


TEXT_STREAM_TYPES = {FILE, STRINGIO, TEXT_STREAM}


def is_text_stream_type(t: Type) -> bool:
    t = unopt(t)
    arms = t.arms if isinstance(t, TUnion) else (t,)
    return all(arm in TEXT_STREAM_TYPES or arm in (NONE, BOTTOM) for arm in arms)


def supports_text_stream_identity(left: Type, right: Type) -> bool:
    left, right = unopt(left), unopt(right)
    def stream_type(t: Type) -> bool:
        return all(a in TEXT_STREAM_TYPES for a in t.arms) if isinstance(t, TUnion) else t in TEXT_STREAM_TYPES
    if stream_type(left):
        return stream_type(right) or right in (NONE, BOTTOM)
    return stream_type(right) and left in (NONE, BOTTOM)

