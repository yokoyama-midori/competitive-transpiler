"""datetime: date, datetime, timedelta (without time zones). C++ implementation: runtime/41_datetime.h."""

from __future__ import annotations

import ast
import re

from ..errors import CompileError
from ..types import BOOL, FLOAT, INT, STR, Type, is_intlike
from .registry import INT_KIND, LIBS, OPT_INT_KIND, STR_KIND, Kind, P

LIBS.module("datetime", "datetime.date", "datetime.datetime", runtime=("41_datetime",))

DATE = LIBS.opaque_type("datetime.date", "rt::Date", unionable=True)
DATETIME = LIBS.opaque_type("datetime.datetime", "rt::DateTime", unionable=True)
TIMEDELTA = LIBS.opaque_type("datetime.timedelta", "rt::TimeDelta", unionable=True)

# timedelta arguments: int and float (float is split into integer and fractional parts as in CPython)
INT_OR_FLOAT_KIND = Kind("int or float", lambda t: is_intlike(t) or t == FLOAT,
                lambda gen, e, code, t: f"rt::DtNum(double({code}))" if t == FLOAT else gen.as_int(code, t))

ZERO = "INT64_C(0)"
NO_INT = "std::optional<int64_t>()"

# ---- constructors and functions
LIBS.func("datetime.date", [P("year", INT_KIND), P("month", INT_KIND), P("day", INT_KIND)], DATE,
          "rt::MakeDate({year}, {month}, {day})")
LIBS.func("datetime.datetime",
          [P("year", INT_KIND), P("month", INT_KIND), P("day", INT_KIND), P("hour", INT_KIND, ZERO),
           P("minute", INT_KIND, ZERO), P("second", INT_KIND, ZERO), P("microsecond", INT_KIND, ZERO)], DATETIME,
          "rt::MakeDateTime({year}, {month}, {day}, {hour}, {minute}, {second}, {microsecond})")
LIBS.func("datetime.timedelta",
          [P("days", INT_OR_FLOAT_KIND, ZERO), P("seconds", INT_OR_FLOAT_KIND, ZERO), P("microseconds", INT_OR_FLOAT_KIND, ZERO),
           P("milliseconds", INT_OR_FLOAT_KIND, ZERO), P("minutes", INT_OR_FLOAT_KIND, ZERO), P("hours", INT_OR_FLOAT_KIND, ZERO),
           P("weeks", INT_OR_FLOAT_KIND, ZERO)], TIMEDELTA,
          "rt::MakeDelta({days}, {seconds}, {microseconds}, {milliseconds}, {minutes}, {hours}, {weeks})")
LIBS.func("datetime.date.fromordinal", [P("n", INT_KIND)], DATE, "rt::DateFromOrdinal({n})")
LIBS.func("datetime.datetime.strptime", [P("data", STR_KIND), P("format", STR_KIND)], DATETIME,
          "rt::DateTimeStrptime({data}, {format})")

# ---- methods
STRFTIME_DIRECTIVES = "aAwdbBmyYHIpMSfjUW%"


def check_strftime(infer, args: dict[str, ast.expr], types: dict[str, Type], e: ast.Call, scope) -> None:
    f = args["format"]
    if isinstance(f, ast.Constant) and isinstance(f.value, str):
        bad = [c for c in re.findall(r"%(.)", f.value, re.S) if c not in STRFTIME_DIRECTIVES]
        if bad:
            raise CompileError(f"strftime directive %{bad[0]} is not supported", e.lineno)


def replace_params(*names: str) -> list[P]:
    return [P(n, OPT_INT_KIND, NO_INT) for n in names]


for typ, pre in ((DATE, "Date"), (DATETIME, "DateTime")):
    LIBS.method(typ, "weekday", [], INT, f"rt::{pre}Weekday({{self}})")
    LIBS.method(typ, "isoweekday", [], INT, f"rt::{pre}IsoWeekday({{self}})")
    LIBS.method(typ, "toordinal", [], INT, f"rt::{pre}ToOrdinal({{self}})")
    LIBS.method(typ, "strftime", [P("format", STR_KIND)], STR, f"rt::{pre}Strftime({{self}}, {{format}})", check_strftime)
LIBS.method(DATE, "isoformat", [], STR, "rt::DateIsoFormat({self})")
LIBS.method(DATE, "replace", replace_params("year", "month", "day"), DATE, "rt::DateReplace({self}, {year}, {month}, {day})")
LIBS.method(DATETIME, "date", [], DATE, "rt::DateTimeDate({self})")
LIBS.method(DATETIME, "isoformat", [P("sep", STR_KIND, 'rt::Str("T")')], STR, "rt::DateTimeIsoFormat({self}, {sep})")
LIBS.method(DATETIME, "replace", replace_params("year", "month", "day", "hour", "minute", "second", "microsecond"), DATETIME,
            "rt::DateTimeReplace({self}, {year}, {month}, {day}, {hour}, {minute}, {second}, {microsecond})")
LIBS.method(TIMEDELTA, "total_seconds", [], FLOAT, "rt::TdTotalSeconds({self})")

# ---- attributes
for name in ("year", "month", "day"):
    LIBS.attr(DATE, name, INT, f"({{self}}).{name}")
for name in ("year", "month", "day", "hour", "minute", "second", "microsecond"):
    LIBS.attr(DATETIME, name, INT, f"({{self}}).{name}")
for name in ("days", "seconds", "microseconds"):
    LIBS.attr(TIMEDELTA, name, INT, f"({{self}}).{name}")

# ---- arithmetic
for a, b, r in ((TIMEDELTA, TIMEDELTA, TIMEDELTA), (DATE, TIMEDELTA, DATE), (TIMEDELTA, DATE, DATE),
                (DATETIME, TIMEDELTA, DATETIME), (TIMEDELTA, DATETIME, DATETIME)):
    LIBS.binop(a, "+", b, r, "({l} + {r})")
for a, b, r in ((TIMEDELTA, TIMEDELTA, TIMEDELTA), (DATE, DATE, TIMEDELTA), (DATETIME, DATETIME, TIMEDELTA),
                (DATE, TIMEDELTA, DATE), (DATETIME, TIMEDELTA, DATETIME)):
    LIBS.binop(a, "-", b, r, "({l} - {r})")
LIBS.binop(TIMEDELTA, "*", "int", TIMEDELTA, "({l} * {r})")
LIBS.binop("int", "*", TIMEDELTA, TIMEDELTA, "({l} * {r})")
LIBS.binop(TIMEDELTA, "//", "int", TIMEDELTA, "rt::TdFloorDiv({l}, {r})")
LIBS.binop(TIMEDELTA, "//", TIMEDELTA, INT, "rt::TdFloorDiv({l}, {r})")
LIBS.binop(TIMEDELTA, "/", "int", TIMEDELTA, "rt::TdDiv({l}, {r})")
LIBS.binop(TIMEDELTA, "/", TIMEDELTA, FLOAT, "rt::TdDiv({l}, {r})")
LIBS.binop(TIMEDELTA, "%", TIMEDELTA, TIMEDELTA, "rt::TdMod({l}, {r})")
LIBS.unary("-", TIMEDELTA, TIMEDELTA, "(-{x})")
LIBS.unary("+", TIMEDELTA, TIMEDELTA, "(+{x})")
LIBS.unary("abs", TIMEDELTA, TIMEDELTA, "rt::Abs({x})")

LIBS.formattable(DATE, DATETIME, TIMEDELTA)
