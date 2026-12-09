"""string: character constants."""

from __future__ import annotations

from ..types import STR
from .registry import LIBS

LIBS.module("string")

LIBS.const("string.ascii_lowercase", STR, 'rt::Str("abcdefghijklmnopqrstuvwxyz")')
LIBS.const("string.ascii_uppercase", STR, 'rt::Str("ABCDEFGHIJKLMNOPQRSTUVWXYZ")')
LIBS.const("string.ascii_letters", STR, 'rt::Str("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")')
LIBS.const("string.digits", STR, 'rt::Str("0123456789")')
LIBS.const("string.hexdigits", STR, 'rt::Str("0123456789abcdefABCDEF")')
LIBS.const("string.octdigits", STR, 'rt::Str("01234567")')
LIBS.const("string.punctuation", STR, 'rt::Str("!\\"#$%&\'()*+,-./:;<=>?@[\\\\]^_`{|}~")')
LIBS.const("string.whitespace", STR, 'rt::Str(" \\t\\n\\r\\x0b\\x0c")')
LIBS.const("string.printable", STR, 'rt::Str("0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ!\\"#$%&\'()*+,-./:;<=>?@[\\\\]^_`{|}~ \\t\\n\\r\\x0b\\x0c")')
