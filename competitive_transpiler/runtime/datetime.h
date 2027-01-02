// ---------------------------------------------------------------------------
// datetime: date, datetime and timedelta (the proleptic Gregorian calendar; the
// algorithms and the error messages are those of CPython's datetime module).
// There is no time zone, and no today() or now(): they depend on the clock.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_DATETIME_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_DATETIME_H_
#include <string_view>
#include <cinttypes>
#include "prelude.h"
#include "exceptions.h"
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

using DtInt128 = __int128;

constexpr int64_t kDtUsPerSecond = 1000000;
constexpr int64_t kDtSecondsPerDay = 86400;
constexpr int64_t kDtUsPerDay = 86400LL * 1000000LL;
constexpr int64_t kDtMaxDeltaDays = 999999999;
constexpr int64_t kDtMaxOrdinal = 3652059;  // date(9999, 12, 31).toordinal()

inline std::string DtStr128(DtInt128 v) {
  if (v == 0) return "0";
  const bool negative = v < 0;
  unsigned __int128 u = negative ? static_cast<unsigned __int128>(0) -
                                       static_cast<unsigned __int128>(v)
                                 : static_cast<unsigned __int128>(v);
  std::string s;
  while (u != 0) {
    s += static_cast<char>('0' + static_cast<int>(u % 10));
    u /= 10;
  }
  if (negative) s += '-';
  std::reverse(s.begin(), s.end());
  return s;
}

inline std::string DtFormat(const char* format, int64_t a, int64_t b = 0,
                            int64_t c = 0) {
  char buffer[96];
  std::snprintf(buffer, sizeof buffer, format, static_cast<intmax_t>(a),
                static_cast<intmax_t>(b), static_cast<intmax_t>(c));
  return buffer;
}

// ---- timedelta: days, seconds in [0, 86400), microseconds in [0, 1000000)

struct TimeDelta {
  int64_t days = 0;
  int64_t seconds = 0;
  int64_t microseconds = 0;
};

inline DtInt128 DeltaMicros(const TimeDelta& t) {
  return (static_cast<DtInt128>(t.days) * kDtSecondsPerDay + t.seconds) *
             kDtUsPerSecond +
         t.microseconds;
}

inline TimeDelta DeltaFromMicros(DtInt128 total) {
  DtInt128 days = total / kDtUsPerDay;
  DtInt128 rest = total % kDtUsPerDay;
  if (rest < 0) {
    rest += kDtUsPerDay;
    days -= 1;
  }
  if (days > INT32_MAX || days < INT32_MIN)
    Fatal("OverflowError", "Python int too large to convert to C int");
  if (days > kDtMaxDeltaDays || days < -kDtMaxDeltaDays) {
    Fatal("OverflowError",
          "days=" + DtStr128(days) + "; must have magnitude <= 999999999");
  }
  return TimeDelta{static_cast<int64_t>(days),
                   static_cast<int64_t>(rest / kDtUsPerSecond),
                   static_cast<int64_t>(rest % kDtUsPerSecond)};
}

// A timedelta argument can contribute whole and fractional units.
struct DtNum {
  bool is_float = false;
  int64_t i = 0;
  double f = 0.0;
  DtNum() = default;
  DtNum(int64_t v) : i(v) {}       // NOLINT: implicit by design.
  DtNum(int v) : i(v) {}           // NOLINT
  DtNum(bool v) : i(v ? 1 : 0) {}  // NOLINT
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  DtNum(const Int& v)
      : i(IdxOf(v)) {}  // NOLINT: values beyond 64 bits raise OverflowError
#endif
  DtNum(double v) : is_float(true), f(v) {}  // NOLINT
};

struct DtMicrosecondSum {
  DtInt128 whole = 0;
  double fraction = 0.0;

  void Add(const DtNum& value, int64_t units) {
    if (!value.is_float) {
      whole += static_cast<DtInt128>(value.i) * units;
      return;
    }
    if (std::isnan(value.f))
      Fatal("ValueError", "cannot convert float NaN to integer");
    if (std::isinf(value.f))
      Fatal("OverflowError", "cannot convert float infinity to integer");
    const double integer_units = std::trunc(value.f);
    // Leave room for the other six terms in the signed accumulator.
    if (std::abs(integer_units) > 1e30 ||
        std::abs(integer_units) >=
            std::ldexp(1.0, 124) / static_cast<double>(units)) {
      Fatal("OverflowError", "Python int too large to convert to C int");
    }
    const double residual =
        (value.f - integer_units) * static_cast<double>(units);
    const auto residual_whole = static_cast<int64_t>(residual);
    whole += static_cast<DtInt128>(integer_units) * units + residual_whole;
    fraction += residual - static_cast<double>(residual_whole);
  }

  DtInt128 Rounded() const {
    const auto carried = static_cast<int64_t>(fraction);
    const DtInt128 base = whole + carried;
    const double residue = fraction - static_cast<double>(carried);
    const double distance = std::abs(residue);
    if (distance > 0.5 || (distance == 0.5 && base % 2 != 0)) {
      return base + (residue < 0.0 ? -1 : 1);
    }
    return base;
  }
};

// timedelta(days, seconds, microseconds, milliseconds, minutes, hours, weeks)
inline TimeDelta MakeDelta(const DtNum& days, const DtNum& seconds,
                           const DtNum& microseconds, const DtNum& milliseconds,
                           const DtNum& minutes, const DtNum& hours,
                           const DtNum& weeks) {
  DtMicrosecondSum sum;
  sum.Add(microseconds, 1);
  sum.Add(milliseconds, 1000);
  sum.Add(seconds, kDtUsPerSecond);
  sum.Add(minutes, 60 * kDtUsPerSecond);
  sum.Add(hours, 3600 * kDtUsPerSecond);
  sum.Add(days, kDtUsPerDay);
  sum.Add(weeks, 7 * kDtUsPerDay);
  return DeltaFromMicros(sum.Rounded());
}

inline int DeltaCompare(const TimeDelta& a, const TimeDelta& b) {
  const DtInt128 x = DeltaMicros(a);
  const DtInt128 y = DeltaMicros(b);
  return x < y ? -1 : (x > y ? 1 : 0);
}
inline bool operator==(const TimeDelta& a, const TimeDelta& b) {
  return DeltaCompare(a, b) == 0;
}
inline bool operator!=(const TimeDelta& a, const TimeDelta& b) {
  return DeltaCompare(a, b) != 0;
}
inline bool operator<(const TimeDelta& a, const TimeDelta& b) {
  return DeltaCompare(a, b) < 0;
}
inline bool operator<=(const TimeDelta& a, const TimeDelta& b) {
  return DeltaCompare(a, b) <= 0;
}
inline bool operator>(const TimeDelta& a, const TimeDelta& b) {
  return DeltaCompare(a, b) > 0;
}
inline bool operator>=(const TimeDelta& a, const TimeDelta& b) {
  return DeltaCompare(a, b) >= 0;
}

inline TimeDelta operator+(const TimeDelta& a, const TimeDelta& b) {
  return DeltaFromMicros(DeltaMicros(a) + DeltaMicros(b));
}
inline TimeDelta operator-(const TimeDelta& a, const TimeDelta& b) {
  return DeltaFromMicros(DeltaMicros(a) - DeltaMicros(b));
}
inline TimeDelta operator-(const TimeDelta& a) {
  return DeltaFromMicros(-DeltaMicros(a));
}
inline TimeDelta operator+(const TimeDelta& a) { return a; }

inline TimeDelta operator*(const TimeDelta& a, int64_t n) {
  DtInt128 product;
  if (__builtin_mul_overflow(DeltaMicros(a), static_cast<DtInt128>(n),
                             &product)) {
    Fatal("OverflowError", "Python int too large to convert to C int");
  }
  return DeltaFromMicros(product);
}
inline TimeDelta operator*(int64_t n, const TimeDelta& a) { return a * n; }

inline DtInt128 DtFloorDiv128(DtInt128 a, DtInt128 b) {
  DtInt128 q = a / b;
  if ((a % b != 0) && ((a < 0) != (b < 0))) q -= 1;
  return q;
}

// timedelta // int
inline TimeDelta TdFloorDiv(const TimeDelta& a, int64_t n) {
  if (n == 0) Fatal("ZeroDivisionError", "integer division or modulo by zero");
  return DeltaFromMicros(DtFloorDiv128(DeltaMicros(a), n));
}

// timedelta // timedelta
inline int64_t TdFloorDiv(const TimeDelta& a, const TimeDelta& b) {
  const DtInt128 y = DeltaMicros(b);
  if (y == 0) Fatal("ZeroDivisionError", "integer division or modulo by zero");
  return static_cast<int64_t>(DtFloorDiv128(DeltaMicros(a), y));
}

// timedelta % timedelta
inline TimeDelta TdMod(const TimeDelta& a, const TimeDelta& b) {
  const DtInt128 y = DeltaMicros(b);
  if (y == 0) Fatal("ZeroDivisionError", "integer division or modulo by zero");
  const DtInt128 x = DeltaMicros(a);
  return DeltaFromMicros(x - DtFloorDiv128(x, y) * y);
}

// An exact quotient of two integers, rounded to a double (a and b are exact in
// a double unless they are huge).
inline double DtTrueDiv128(DtInt128 a, DtInt128 b) {
  const DtInt128 limit = static_cast<DtInt128>(1) << 53;
  if (a > -limit && a < limit && b > -limit && b < limit)
    return static_cast<double>(a) / static_cast<double>(b);
  return static_cast<double>(static_cast<long double>(a) /
                             static_cast<long double>(b));
}

// timedelta / timedelta
inline double TdDiv(const TimeDelta& a, const TimeDelta& b) {
  const DtInt128 y = DeltaMicros(b);
  if (y == 0) Fatal("ZeroDivisionError", "division by zero");
  return DtTrueDiv128(DeltaMicros(a), y);
}

// timedelta / int: the microseconds are rounded half to even.
inline TimeDelta TdDiv(const TimeDelta& a, int64_t n) {
  if (n == 0) Fatal("ZeroDivisionError", "division by zero");
  const DtInt128 x = DeltaMicros(a);
  DtInt128 q = DtFloorDiv128(x, n);
  DtInt128 r = x - q * n;  // 0 <= r < n for n > 0, n < r <= 0 for n < 0
  r *= 2;
  const bool above_half = n > 0 ? r > n : r < n;
  if (above_half || (r == n && (q % 2 != 0))) q += 1;
  return DeltaFromMicros(q);
}

inline TimeDelta Abs(const TimeDelta& a) { return a.days < 0 ? -a : a; }
inline bool Truth(const TimeDelta& a) {
  return a.days != 0 || a.seconds != 0 || a.microseconds != 0;
}
inline double TdTotalSeconds(const TimeDelta& a) {
  return DtTrueDiv128(DeltaMicros(a), kDtUsPerSecond);
}

inline std::string ToStr(const TimeDelta& t) {
  const int64_t minutes = t.seconds / 60;
  std::string s = DtFormat("%" PRIdMAX ":%02" PRIdMAX ":%02" PRIdMAX,
                           minutes / 60, minutes % 60, t.seconds % 60);
  if (t.days != 0) {
    s = std::to_string(t.days) + " day" +
        ((t.days != 1 && t.days != -1) ? "s" : "") + ", " + s;
  }
  if (t.microseconds != 0) s += DtFormat(".%06" PRIdMAX, t.microseconds);
  return s;
}

inline std::string Repr(const TimeDelta& t) {
  std::string parts;
  if (t.days != 0) parts += "days=" + std::to_string(t.days);
  if (t.seconds != 0)
    parts += (parts.empty() ? "" : ", ") + std::string("seconds=") +
             std::to_string(t.seconds);
  if (t.microseconds != 0) {
    parts += (parts.empty() ? "" : ", ") + std::string("microseconds=") +
             std::to_string(t.microseconds);
  }
  return "datetime.timedelta(" + (parts.empty() ? std::string("0") : parts) +
         ")";
}

// ---- the calendar

inline bool DtIsLeap(int64_t year) {
  return year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
}

inline int64_t DtDaysInMonth(int64_t year, int64_t month) {
  static const int64_t days[] = {-1, 31, 28, 31, 30, 31, 30,
                                 31, 31, 30, 31, 30, 31};
  return month == 2 && DtIsLeap(year) ? 29 : days[month];
}

inline int64_t DtDaysBeforeYear(int64_t year) {
  const int64_t y = year - 1;
  return y * 365 + y / 4 - y / 100 + y / 400;
}

inline int64_t DtDaysBeforeMonth(int64_t year, int64_t month) {
  static const int64_t before[] = {-1,  0,   31,  59,  90,  120, 151,
                                   181, 212, 243, 273, 304, 334};
  return before[month] + (month > 2 && DtIsLeap(year) ? 1 : 0);
}

inline int64_t DtYmdToOrdinal(int64_t year, int64_t month, int64_t day) {
  return DtDaysBeforeYear(year) + DtDaysBeforeMonth(year, month) + day;
}

// Locate the year within a Gregorian cycle, then consume whole months.
// Callers supply a positive ordinal; the result may exceed year 9999.
inline void DtOrdinalToYmd(int64_t n, int64_t* year, int64_t* month,
                           int64_t* day) {
  constexpr int64_t cycle_days = 400 * 365 + 97;
  const int64_t elapsed = n - 1;
  const int64_t cycle = elapsed / cycle_days;
  const int64_t day_in_cycle = elapsed % cycle_days;
  int64_t first = 1, after = 401;
  while (after - first > 1) {
    const int64_t middle = first + (after - first) / 2;
    if (DtDaysBeforeYear(middle) <= day_in_cycle)
      first = middle;
    else
      after = middle;
  }
  int64_t remaining = day_in_cycle - DtDaysBeforeYear(first);
  int64_t m = 1;
  while (remaining >= DtDaysInMonth(first, m)) {
    remaining -= DtDaysInMonth(first, m);
    ++m;
  }
  *year = cycle * 400 + first;
  *month = m;
  *day = remaining + 1;
}

inline void DtCheckDate(int64_t year, int64_t month, int64_t day) {
  if (year < 1 || year > 9999)
    Fatal("ValueError", "year " + std::to_string(year) + " is out of range");
  if (month < 1 || month > 12) Fatal("ValueError", "month must be in 1..12");
  if (day < 1 || day > DtDaysInMonth(year, month))
    Fatal("ValueError", "day is out of range for month");
}

inline void DtCheckTime(int64_t hour, int64_t minute, int64_t second,
                        int64_t microsecond) {
  if (hour < 0 || hour > 23) Fatal("ValueError", "hour must be in 0..23");
  if (minute < 0 || minute > 59) Fatal("ValueError", "minute must be in 0..59");
  if (second < 0 || second > 59) Fatal("ValueError", "second must be in 0..59");
  if (microsecond < 0 || microsecond > 999999)
    Fatal("ValueError", "microsecond must be in 0..999999");
}

// ---- date

struct Date {
  int64_t year = 1;
  int64_t month = 1;
  int64_t day = 1;
};

inline Date MakeDate(int64_t year, int64_t month, int64_t day) {
  DtCheckDate(year, month, day);
  return Date{year, month, day};
}

inline int64_t DateToOrdinal(const Date& d) {
  return DtYmdToOrdinal(d.year, d.month, d.day);
}

inline Date DateFromOrdinal(int64_t n) {
  if (n < 1) Fatal("ValueError", "ordinal must be >= 1");
  int64_t y, m, d;
  DtOrdinalToYmd(n, &y, &m, &d);
  return MakeDate(y, m, d);
}

inline Date DtDateFromOrdinalChecked(
    int64_t n) {  // the result of an addition: out of range is an OverflowError
  if (n < 1 || n > kDtMaxOrdinal)
    Fatal("OverflowError", "date value out of range");
  int64_t y, m, d;
  DtOrdinalToYmd(n, &y, &m, &d);
  return Date{y, m, d};
}

inline int DateCompare(const Date& a, const Date& b) {
  if (a.year != b.year) return a.year < b.year ? -1 : 1;
  if (a.month != b.month) return a.month < b.month ? -1 : 1;
  if (a.day != b.day) return a.day < b.day ? -1 : 1;
  return 0;
}
inline bool operator==(const Date& a, const Date& b) {
  return DateCompare(a, b) == 0;
}
inline bool operator!=(const Date& a, const Date& b) {
  return DateCompare(a, b) != 0;
}
inline bool operator<(const Date& a, const Date& b) {
  return DateCompare(a, b) < 0;
}
inline bool operator<=(const Date& a, const Date& b) {
  return DateCompare(a, b) <= 0;
}
inline bool operator>(const Date& a, const Date& b) {
  return DateCompare(a, b) > 0;
}
inline bool operator>=(const Date& a, const Date& b) {
  return DateCompare(a, b) >= 0;
}

inline Date operator+(const Date& d, const TimeDelta& t) {
  return DtDateFromOrdinalChecked(DateToOrdinal(d) + t.days);
}
inline Date operator+(const TimeDelta& t, const Date& d) { return d + t; }
inline Date operator-(const Date& d, const TimeDelta& t) {
  return DtDateFromOrdinalChecked(DateToOrdinal(d) - t.days);
}
inline TimeDelta operator-(const Date& a, const Date& b) {
  return TimeDelta{DateToOrdinal(a) - DateToOrdinal(b), 0, 0};
}

inline int64_t DateWeekday(const Date& d) { return (DateToOrdinal(d) + 6) % 7; }
inline int64_t DateIsoWeekday(const Date& d) {
  const int64_t w = DateToOrdinal(d) % 7;
  return w == 0 ? 7 : w;
}
inline Str DateIsoFormat(const Date& d) {
  return DtFormat("%04" PRIdMAX "-%02" PRIdMAX "-%02" PRIdMAX, d.year, d.month,
                  d.day);
}
inline std::string ToStr(const Date& d) { return DateIsoFormat(d); }
inline std::string Repr(const Date& d) {
  return "datetime.date(" + std::to_string(d.year) + ", " +
         std::to_string(d.month) + ", " + std::to_string(d.day) + ")";
}
inline bool Truth(const Date&) { return true; }

inline Date DateReplace(const Date& d, std::optional<int64_t> year,
                        std::optional<int64_t> month,
                        std::optional<int64_t> day) {
  return MakeDate(year.value_or(d.year), month.value_or(d.month),
                  day.value_or(d.day));
}

// ---- datetime

struct DateTime {
  int64_t year = 1;
  int64_t month = 1;
  int64_t day = 1;
  int64_t hour = 0;
  int64_t minute = 0;
  int64_t second = 0;
  int64_t microsecond = 0;
};

inline DateTime MakeDateTime(int64_t year, int64_t month, int64_t day,
                             int64_t hour, int64_t minute, int64_t second,
                             int64_t microsecond) {
  DtCheckDate(year, month, day);
  DtCheckTime(hour, minute, second, microsecond);
  return DateTime{year, month, day, hour, minute, second, microsecond};
}

inline Date DateTimeDate(const DateTime& t) {
  return Date{t.year, t.month, t.day};
}
inline int64_t DateTimeToOrdinal(const DateTime& t) {
  return DtYmdToOrdinal(t.year, t.month, t.day);
}
inline int64_t DateTimeWeekday(const DateTime& t) {
  return DateWeekday(DateTimeDate(t));
}
inline int64_t DateTimeIsoWeekday(const DateTime& t) {
  return DateIsoWeekday(DateTimeDate(t));
}

// the microseconds since the ordinal 0
inline DtInt128 DateTimeMicros(const DateTime& t) {
  return ((static_cast<DtInt128>(DateTimeToOrdinal(t)) * kDtSecondsPerDay) +
          t.hour * 3600 + t.minute * 60 + t.second) *
             kDtUsPerSecond +
         t.microsecond;
}

inline DateTime DateTimeFromMicros(DtInt128 total) {
  const DtInt128 days = DtFloorDiv128(total, kDtUsPerDay);
  const DtInt128 rest = total - days * kDtUsPerDay;
  if (days < 1 || days > kDtMaxOrdinal)
    Fatal("OverflowError", "date value out of range");
  int64_t y, m, d;
  DtOrdinalToYmd(static_cast<int64_t>(days), &y, &m, &d);
  const int64_t seconds = static_cast<int64_t>(rest / kDtUsPerSecond);
  return DateTime{y,
                  m,
                  d,
                  seconds / 3600,
                  seconds / 60 % 60,
                  seconds % 60,
                  static_cast<int64_t>(rest % kDtUsPerSecond)};
}

inline int DateTimeCompare(const DateTime& a, const DateTime& b) {
  const DtInt128 x = DateTimeMicros(a);
  const DtInt128 y = DateTimeMicros(b);
  return x < y ? -1 : (x > y ? 1 : 0);
}
inline bool operator==(const DateTime& a, const DateTime& b) {
  return DateTimeCompare(a, b) == 0;
}
inline bool operator!=(const DateTime& a, const DateTime& b) {
  return DateTimeCompare(a, b) != 0;
}
inline bool operator<(const DateTime& a, const DateTime& b) {
  return DateTimeCompare(a, b) < 0;
}
inline bool operator<=(const DateTime& a, const DateTime& b) {
  return DateTimeCompare(a, b) <= 0;
}
inline bool operator>(const DateTime& a, const DateTime& b) {
  return DateTimeCompare(a, b) > 0;
}
inline bool operator>=(const DateTime& a, const DateTime& b) {
  return DateTimeCompare(a, b) >= 0;
}

inline DateTime operator+(const DateTime& t, const TimeDelta& d) {
  return DateTimeFromMicros(DateTimeMicros(t) + DeltaMicros(d));
}
inline DateTime operator+(const TimeDelta& d, const DateTime& t) {
  return t + d;
}
inline DateTime operator-(const DateTime& t, const TimeDelta& d) {
  return DateTimeFromMicros(DateTimeMicros(t) - DeltaMicros(d));
}
inline TimeDelta operator-(const DateTime& a, const DateTime& b) {
  return DeltaFromMicros(DateTimeMicros(a) - DateTimeMicros(b));
}

inline Str DateTimeIsoFormat(const DateTime& t, const Str& sep) {
  if (sep.size() != 1)
    Fatal("TypeError",
          "isoformat() argument 1 must be a unicode character, not str");
  std::string s = DtFormat("%04" PRIdMAX "-%02" PRIdMAX "-%02" PRIdMAX, t.year,
                           t.month, t.day) +
                  sep +
                  DtFormat("%02" PRIdMAX ":%02" PRIdMAX ":%02" PRIdMAX, t.hour,
                           t.minute, t.second);
  if (t.microsecond != 0) s += DtFormat(".%06" PRIdMAX, t.microsecond);
  return s;
}
inline std::string ToStr(const DateTime& t) {
  return DateTimeIsoFormat(t, " ");
}
inline std::string Repr(const DateTime& t) {
  std::vector<int64_t> v = {t.year,   t.month,  t.day,        t.hour,
                            t.minute, t.second, t.microsecond};
  if (v.back() == 0) v.pop_back();
  if (v.back() == 0) v.pop_back();
  std::string s = "datetime.datetime(";
  for (size_t i = 0; i < v.size(); ++i)
    s += (i ? ", " : "") + std::to_string(v[i]);
  return s + ")";
}
inline bool Truth(const DateTime&) { return true; }

inline DateTime DateTimeReplace(const DateTime& t, std::optional<int64_t> year,
                                std::optional<int64_t> month,
                                std::optional<int64_t> day,
                                std::optional<int64_t> hour,
                                std::optional<int64_t> minute,
                                std::optional<int64_t> second,
                                std::optional<int64_t> microsecond) {
  return MakeDateTime(year.value_or(t.year), month.value_or(t.month),
                      day.value_or(t.day), hour.value_or(t.hour),
                      minute.value_or(t.minute), second.value_or(t.second),
                      microsecond.value_or(t.microsecond));
}

// ---- hashing (dict keys, set elements)

template <>
struct Hasher<TimeDelta> {
  size_t operator()(const TimeDelta& t) const {
    return Hasher<int64_t>()(t.days) * 1000003 ^
           Hasher<int64_t>()(t.seconds) * 1009 ^
           Hasher<int64_t>()(t.microseconds);
  }
};
template <>
struct Hasher<Date> {
  size_t operator()(const Date& d) const {
    return Hasher<int64_t>()(DateToOrdinal(d));
  }
};
template <>
struct Hasher<DateTime> {
  size_t operator()(const DateTime& t) const {
    return Hasher<int64_t>()(
        static_cast<int64_t>(DateTimeMicros(t) % 9223372036854775783LL));
  }
};

// ---- strftime: the directives %a %A %w %d %b %B %m %y %Y %H %I %p %M %S %f %j
// %U %W %%
// (%Y is not padded, like the C library of Linux, which CPython calls)

inline const char* const* DtMonthNames() {
  static const char* const names[] = {
      "",     "January", "February",  "March",   "April",    "May",     "June",
      "July", "August",  "September", "October", "November", "December"};
  return names;
}
inline const char* const* DtDayNames() {
  static const char* const names[] = {"Monday",   "Tuesday", "Wednesday",
                                      "Thursday", "Friday",  "Saturday",
                                      "Sunday"};
  return names;
}

inline Str DtStrftime(int64_t year, int64_t month, int64_t day, int64_t hour,
                      int64_t minute, int64_t second, int64_t microsecond,
                      const Str& format) {
  const int64_t weekday = DateWeekday(Date{year, month, day});  // Monday is 0
  const int64_t yday = DtDaysBeforeMonth(year, month) + day;    // 1-based
  Str out;
  for (size_t i = 0; i < format.size(); ++i) {
    if (format[i] != '%' || i + 1 == format.size()) {
      out += format[i];  // (a lone '%' at the end stays)
      continue;
    }
    const char c = format[++i];
    switch (c) {
      case 'a':
        out += Str(DtDayNames()[weekday]).substr(0, 3);
        break;
      case 'A':
        out += DtDayNames()[weekday];
        break;
      case 'w':
        out += std::to_string((weekday + 1) % 7);
        break;
      case 'd':
        out += DtFormat("%02" PRIdMAX, day);
        break;
      case 'b':
        out += Str(DtMonthNames()[month]).substr(0, 3);
        break;
      case 'B':
        out += DtMonthNames()[month];
        break;
      case 'm':
        out += DtFormat("%02" PRIdMAX, month);
        break;
      case 'y':
        out += DtFormat("%02" PRIdMAX, year % 100);
        break;
      case 'Y':
        out += std::to_string(year);
        break;
      case 'H':
        out += DtFormat("%02" PRIdMAX, hour);
        break;
      case 'I':
        out += DtFormat("%02" PRIdMAX, hour % 12 == 0 ? 12 : hour % 12);
        break;
      case 'p':
        out += hour < 12 ? "AM" : "PM";
        break;
      case 'M':
        out += DtFormat("%02" PRIdMAX, minute);
        break;
      case 'S':
        out += DtFormat("%02" PRIdMAX, second);
        break;
      case 'f':
        out += DtFormat("%06" PRIdMAX, microsecond);
        break;
      case 'j':
        out += DtFormat("%03" PRIdMAX, yday);
        break;
      case 'U':
        out += DtFormat("%02" PRIdMAX, (yday - 1 + 7 - (weekday + 1) % 7) / 7);
        break;
      case 'W':
        out += DtFormat("%02" PRIdMAX, (yday - 1 + 7 - weekday) / 7);
        break;
      case '%':
        out += '%';
        break;
      default:
        Fatal("NotImplementedError",
              std::string("strftime directive %") + c + " is not supported");
    }
  }
  return out;
}

inline Str DateStrftime(const Date& d, const Str& format) {
  return DtStrftime(d.year, d.month, d.day, 0, 0, 0, 0, format);
}
inline Str DateTimeStrftime(const DateTime& t, const Str& format) {
  return DtStrftime(t.year, t.month, t.day, t.hour, t.minute, t.second,
                    t.microsecond, format);
}

// format(x, spec): a non-empty spec of a date or a datetime is a strftime
// format
inline Str Format(const Date& d, const Str& spec) {
  return spec.empty() ? ToStr(d) : DateStrftime(d, spec);
}
inline Str Format(const DateTime& t, const Str& spec) {
  return spec.empty() ? ToStr(t) : DateTimeStrftime(t, spec);
}
inline Str Format(const TimeDelta& t, const Str& spec) {
  if (!spec.empty())
    Fatal("TypeError",
          "unsupported format string passed to datetime.timedelta.__format__");
  return ToStr(t);
}

// ---- strptime: parse fields using their width and value constraints.

struct StrpToken {
  enum Kind { kLiteral, kSpace, kDirective } kind;
  char ch;
};

inline bool DtIsSpace(char c) {
  return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f' ||
         c == '\v';
}
inline bool DtIsDigit(char c) { return c >= '0' && c <= '9'; }
inline char DtLower(char c) {
  return (c >= 'A' && c <= 'Z') ? static_cast<char>(c - 'A' + 'a') : c;
}

// A field can accept several widths when the format has no separators.
inline std::vector<size_t> StrpCandidates(char directive, const Str& s,
                                          size_t pos) {
  struct NumberField {
    char directive;
    size_t min_width, max_width;
    int min_value, max_value;
  };
  constexpr NumberField fields[] = {
      {'d', 1, 2, 1, 31},  {'f', 1, 6, 0, 999999}, {'H', 1, 2, 0, 23},
      {'I', 1, 2, 1, 12},  {'m', 1, 2, 1, 12},     {'M', 1, 2, 0, 59},
      {'S', 1, 2, 0, 61},  {'Y', 4, 4, 0, 9999},   {'y', 2, 2, 0, 99},
      {'j', 1, 3, 1, 366},
  };
  for (const auto& field : fields) {
    if (directive != field.directive) continue;
    std::vector<size_t> widths;
    int value = 0;
    for (size_t width = 1; width <= field.max_width && width <= s.size() - pos;
         ++width) {
      const char ch = s[pos + width - 1];
      if (!DtIsDigit(ch)) break;
      value = value * 10 + ch - '0';
      if (width >= field.min_width && value >= field.min_value &&
          value <= field.max_value) {
        widths.push_back(width);
      }
    }
    if (directive == 'd' && s.size() - pos >= 2 && s[pos] == ' ' &&
        s[pos + 1] >= '1' && s[pos + 1] <= '9') {
      widths.push_back(2);
    }
    std::reverse(widths.begin(), widths.end());
    return widths;
  }

  const auto name_width = [&](std::initializer_list<std::string_view> names)
      -> std::vector<size_t> {
    for (const auto name : names) {
      if (name.size() > s.size() - pos) continue;
      const auto begin = s.begin() + pos;
      if (std::equal(name.begin(), name.end(), begin,
                     [](char expected, char actual) {
                       return expected == DtLower(actual);
                     })) {
        return {name.size()};
      }
    }
    return {};
  };
  switch (directive) {
    case 'p':
      return name_width({"am", "pm"});
    case 'b':
      return name_width({"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
                         "sep", "oct", "nov", "dec"});
    case 'B':
      return name_width({"january", "february", "march", "april", "may", "june",
                         "july", "august", "september", "october", "november",
                         "december"});
    case 'a':
      return name_width({"mon", "tue", "wed", "thu", "fri", "sat", "sun"});
    case 'A':
      return name_width({"monday", "tuesday", "wednesday", "thursday", "friday",
                         "saturday", "sunday"});
    default:
      return {};
  }
}

inline bool StrpMatch(const std::vector<StrpToken>& tokens, const Str& s,
                      std::vector<std::pair<char, Str>>* caps, size_t* end) {
  struct FieldMatch {
    size_t pos;
    std::vector<size_t> widths;
    size_t next = 0;
  };
  auto match = [&](size_t field, size_t pos) -> FieldMatch {
    const StrpToken& token = tokens[field];
    if (token.kind == StrpToken::kDirective)
      return {pos, StrpCandidates(token.ch, s, pos)};
    if (token.kind == StrpToken::kLiteral) {
      const bool found = pos < s.size() && DtLower(s[pos]) == DtLower(token.ch);
      return {pos, found ? std::vector<size_t>{1} : std::vector<size_t>{}};
    }
    size_t width = 0;
    while (pos + width < s.size() && DtIsSpace(s[pos + width])) ++width;
    std::vector<size_t> widths;
    for (; width > 0; --width) widths.push_back(width);
    return {pos, std::move(widths)};
  };

  if (tokens.empty()) {
    *end = 0;
    return true;
  }
  std::vector<FieldMatch> path{match(0, 0)};
  while (!path.empty()) {
    FieldMatch& current = path.back();
    if (current.next == current.widths.size()) {
      path.pop_back();
      continue;
    }
    const size_t next_pos = current.pos + current.widths[current.next++];
    if (path.size() < tokens.size()) {
      path.push_back(match(path.size(), next_pos));
      continue;
    }
    *end = next_pos;
    for (size_t i = 0; i < path.size(); ++i) {
      if (tokens[i].kind != StrpToken::kDirective) continue;
      const auto& entry = path[i];
      caps->emplace_back(tokens[i].ch,
                         s.substr(entry.pos, entry.widths[entry.next - 1]));
    }
    return true;
  }
  return false;
}

inline int64_t StrpInt(const Str& text) {
  int64_t v = 0;
  for (char c : text) {
    if (DtIsDigit(c)) v = v * 10 + (c - '0');
  }
  return v;
}

inline int64_t StrpIndex(const Str& text,
                         const std::vector<std::string>& list) {
  for (size_t i = 0; i < list.size(); ++i) {
    bool same = list[i].size() == text.size();
    for (size_t k = 0; same && k < text.size(); ++k)
      same = DtLower(text[k]) == list[i][k];
    if (same) return static_cast<int64_t>(i) + 1;
  }
  return 0;
}

inline DateTime DateTimeStrptime(const Str& data, const Str& format) {
  std::vector<StrpToken> tokens;
  std::string seen;
  for (size_t i = 0; i < format.size(); ++i) {
    const char c = format[i];
    if (DtIsSpace(c)) {
      while (i + 1 < format.size() && DtIsSpace(format[i + 1])) ++i;
      tokens.push_back({StrpToken::kSpace, ' '});
    } else if (c == '%') {
      if (i + 1 == format.size())
        Fatal("ValueError", "stray % in format " + Repr(format));
      const char d = format[++i];
      if (d == '%') {
        tokens.push_back({StrpToken::kLiteral, '%'});
      } else if (std::string("dfHImMSYyjpbBaA").find(d) != std::string::npos) {
        if (seen.find(d) != std::string::npos) {
          Fatal(
              "NotImplementedError",
              std::string("strptime: the directive %") + d + " is used twice");
        }
        seen += d;
        tokens.push_back({StrpToken::kDirective, d});
      } else if (std::string("cGUwWxXzZuV").find(d) != std::string::npos) {
        Fatal("NotImplementedError",
              std::string("strptime directive %") + d + " is not supported");
      } else {
        Fatal("ValueError", "'" + std::string(1, d) +
                                "' is a bad directive in format " +
                                Repr(format));
      }
    } else {
      tokens.push_back({StrpToken::kLiteral, c});
    }
  }
  std::vector<std::pair<char, Str>> caps;
  size_t end = 0;
  if (!StrpMatch(tokens, data, &caps, &end)) {
    Fatal("ValueError",
          "time data " + Repr(data) + " does not match format " + Repr(format));
  }
  if (end != data.size())
    Fatal("ValueError", "unconverted data remains: " + data.substr(end));
  const std::vector<std::string> months = {
      "january", "february", "march",     "april",   "may",      "june",
      "july",    "august",   "september", "october", "november", "december"};
  const std::vector<std::string> abbrs = {"jan", "feb", "mar", "apr",
                                          "may", "jun", "jul", "aug",
                                          "sep", "oct", "nov", "dec"};
  int64_t year = -1, month = 1, day = 1, hour = 0, minute = 0, second = 0,
          fraction = 0, julian = -1;
  Str ampm;
  for (const auto& cap : caps) {
    if (cap.first == 'p') ampm = cap.second;
  }
  for (const auto& cap : caps) {
    const Str& text = cap.second;
    switch (cap.first) {
      case 'y': {
        const int64_t y = StrpInt(text);
        year = y + (y <= 68 ? 2000 : 1900);
        break;
      }
      case 'Y':
        year = StrpInt(text);
        break;
      case 'm':
        month = StrpInt(text);
        break;
      case 'B':
        month = StrpIndex(text, months);
        break;
      case 'b':
        month = StrpIndex(text, abbrs);
        break;
      case 'd':
        day = StrpInt(text);
        break;
      case 'H':
        hour = StrpInt(text);
        break;
      case 'I': {
        hour = StrpInt(text);
        std::string a;
        for (char ch : ampm) a += DtLower(ch);
        if (a.empty() || a == "am") {
          if (hour == 12) hour = 0;
        } else if (a == "pm") {
          if (hour != 12) hour += 12;
        }
        break;
      }
      case 'M':
        minute = StrpInt(text);
        break;
      case 'S':
        second = StrpInt(text);
        break;
      case 'f':
        fraction = StrpInt(text + Str(6 - text.size(), '0'));
        break;
      case 'j':
        julian = StrpInt(text);
        break;
      default:
        break;  // %p (used with %I), %a, %A (the weekday is not used)
    }
  }
  if (year < 0) year = 1900;
  if (julian < 0) {
    DtCheckDate(
        year, month,
        day);  // CPython builds a date here, and the errors are the same
  } else {
    const Date d = DateFromOrdinal(julian - 1 + DtYmdToOrdinal(year, 1, 1));
    year = d.year;
    month = d.month;
    day = d.day;
  }
  return MakeDateTime(year, month, day, hour, minute, second, fraction);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// timedelta and Int arithmetic (values beyond 64 bits raise OverflowError)
inline TimeDelta operator*(const TimeDelta& a, const Int& n) {
  return a * IdxOf(n);
}
inline TimeDelta operator*(const Int& n, const TimeDelta& a) {
  return a * IdxOf(n);
}
inline TimeDelta TdFloorDiv(const TimeDelta& a, const Int& n) {
  return TdFloorDiv(a, IdxOf(n));
}
inline TimeDelta TdDiv(const TimeDelta& a, const Int& n) {
  return TdDiv(a, IdxOf(n));
}
#endif

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_DATETIME_H_
