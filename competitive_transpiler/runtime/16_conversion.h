// ---------------------------------------------------------------------------
// Type conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_16_CONVERSION_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_16_CONVERSION_H_
#include "00_prelude.h"
#include "06_to_str.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

inline bool IsSpace(char c) {
  return c == ' ' || c == '\t' || c == '\n' || c == '\r' || c == '\f' ||
         c == '\v';
}

inline Str Strip(const Str& s) {
  size_t begin = 0;
  size_t end = s.size();
  while (begin < end && IsSpace(s[begin])) ++begin;
  while (end > begin && IsSpace(s[end - 1])) --end;
  return s.substr(begin, end - begin);
}

inline Str LStrip(const Str& s) {
  size_t begin = 0;
  while (begin < s.size() && IsSpace(s[begin])) ++begin;
  return s.substr(begin);
}

inline Str RStrip(const Str& s) {
  size_t end = s.size();
  while (end > 0 && IsSpace(s[end - 1])) --end;
  return s.substr(0, end);
}

inline int64_t ToInt(Idx x) { return x; }
inline int64_t ToInt(bool x) { return x ? 1 : 0; }
inline int64_t ToInt(const Bool8& x) { return static_cast<bool>(x) ? 1 : 0; }

inline Int ToInt(double x) { return DoubleToInt(x); }

// Reads decimal digits from s at *pos, allowing single underscores between
// digits ("1_000"), like Python's numeric literals. Appends the digits (without
// underscores) to *out. Returns false if no digit was read.
inline bool ReadDigits(const Str& s, size_t* pos, Str* out) {
  const size_t begin = *pos;
  bool prev_is_digit = false;
  while (*pos < s.size()) {
    const char c = s[*pos];
    if (c >= '0' && c <= '9') {
      out->push_back(c);
      prev_is_digit = true;
      ++*pos;
    } else if (c == '_' && prev_is_digit && *pos + 1 < s.size() &&
               s[*pos + 1] >= '0' && s[*pos + 1] <= '9') {
      prev_is_digit = false;
      ++*pos;
    } else {
      break;
    }
  }
  return *pos > begin;
}

inline Int ToInt(const Str& original) {
#ifndef COMPETITIVE_TRANSPILER_INT_PROMOTE
  int64_t fast_value;
  const char* begin = original.data();
  const char* end = begin + original.size();
  const auto parsed = std::from_chars(begin, end, fast_value);
  if (parsed.ec == std::errc{} && parsed.ptr == end) return fast_value;
#endif
  const Str s = Strip(original);
  size_t i = 0;
  bool negative = false;
  if (i < s.size() && (s[i] == '+' || s[i] == '-')) {
    negative = s[i] == '-';
    ++i;
  }
  Str digits;
  const bool ok = ReadDigits(s, &i, &digits) && i == s.size();
  if (!ok) {
    Fatal("ValueError",
          "invalid literal for int() with base 10: " + Repr(original));
  }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  return Int::from_string(negative ? "-" + digits : digits);
#endif
  uint64_t value = 0;
  bool overflow = false;
  for (char c : digits) {
    const uint64_t d = static_cast<uint64_t>(c - '0');
    if (value > (UINT64_MAX - d) / 10) overflow = true;
    value = value * 10 + d;
  }
  if (value > (negative ? 9223372036854775808ULL : 9223372036854775807ULL))
    overflow = true;
#ifndef COMPETITIVE_TRANSPILER_INT_WRAP
  if (overflow) IntOverflow();
#endif
  (void)overflow;
  return static_cast<int64_t>(negative ? 0 - value : value);
}

// int(s, base): digits in the given base (2..36, or 0 to follow the prefix), an
// optional sign, and the prefix that matches the base (0x, 0o, 0b). A single
// underscore is allowed between digits and right after the prefix.
inline Int ToIntBase(const Str& original, Idx base) {
  if (base != 0 && (base < 2 || base > 36))
    Fatal("ValueError", "int() base must be >= 2 and <= 36, or 0");
  const Str s = Strip(original);
  size_t i = 0;
  bool negative = false;
  if (i < s.size() && (s[i] == '+' || s[i] == '-')) {
    negative = s[i] == '-';
    ++i;
  }
  int64_t b = base;
  bool prefixed = false;
  if (i + 1 < s.size() && s[i] == '0') {
    const char p =
        static_cast<char>(std::tolower(static_cast<unsigned char>(s[i + 1])));
    const int64_t pb = p == 'x' ? 16 : (p == 'o' ? 8 : (p == 'b' ? 2 : 0));
    if (pb != 0 && (b == 0 || b == pb)) {
      b = pb;
      i += 2;
      prefixed = true;
    }
  }
  if (b == 0) b = 10;
  const size_t digit_start = i;
  uint64_t value = 0;
  bool overflow = false;
  bool ok = true;
  bool seen_digit = false;
  bool underscore_ok =
      prefixed;  // an underscore may follow a prefix, or a digit
  bool last_underscore = false;
  for (; i < s.size() && ok; ++i) {
    const unsigned char c = static_cast<unsigned char>(s[i]);
    if (c == '_') {
      if (!underscore_ok) {
        ok = false;
        break;
      }
      underscore_ok = false;
      last_underscore = true;
      continue;
    }
    int64_t d;
    if (c >= '0' && c <= '9') {
      d = c - '0';
    } else if (std::isalpha(c)) {
      d = std::tolower(c) - 'a' + 10;
    } else {
      ok = false;
      break;
    }
    if (d >= b) {
      ok = false;
      break;
    }
    seen_digit = true;
    underscore_ok = true;
    last_underscore = false;
    const uint64_t ud = static_cast<uint64_t>(d);
    if (value > (UINT64_MAX - ud) / static_cast<uint64_t>(b)) overflow = true;
    value = value * static_cast<uint64_t>(b) + ud;
  }
  if (!seen_digit || last_underscore) ok = false;
  if (!ok) {
    Fatal("ValueError", "invalid literal for int() with base " +
                            std::to_string(base) + ": " + Repr(original));
  }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  {
    Str ds;  // digits (excluding underscores)
    for (size_t k = digit_start; k < s.size(); ++k) {
      if (s[k] != '_') ds += s[k];
    }
    return Int::from_string(negative ? "-" + ds : ds, static_cast<int>(b));
  }
#endif
  if (value > (negative ? 9223372036854775808ULL : 9223372036854775807ULL))
    overflow = true;
#ifndef COMPETITIVE_TRANSPILER_INT_WRAP
  if (overflow) IntOverflow();
#endif
  (void)overflow;
  return static_cast<int64_t>(negative ? 0 - value : value);
}

inline double ToFloat(double x) { return x; }
inline double ToFloat(Idx x) { return static_cast<double>(x); }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline double ToFloat(const Int& x) {
  return x.to_double();
}  // out-of-range values raise OverflowError
#endif
inline double ToFloat(bool x) { return x ? 1.0 : 0.0; }
inline double ToFloat(const Bool8& x) {
  return static_cast<bool>(x) ? 1.0 : 0.0;
}

inline bool EqualsIgnoreCase(const Str& a, const char* b) {
  const size_t n = std::strlen(b);
  if (a.size() != n) return false;
  for (size_t i = 0; i < n; ++i) {
    if (std::tolower(static_cast<unsigned char>(a[i])) != b[i]) return false;
  }
  return true;
}

// float(str): [sign] (inf | infinity | nan | decimal), decimal = digits
// [. digits] [e [sign] digits] or . digits [exponent], with underscores allowed
// between digits. Hexadecimal and other forms accepted by strtod are rejected.
inline double ToFloat(const Str& original) {
  const Str s = Strip(original);
  size_t i = 0;
  bool negative = false;
  if (i < s.size() && (s[i] == '+' || s[i] == '-')) {
    negative = s[i] == '-';
    ++i;
  }
  const Str rest = s.substr(i);
  double value = 0.0;
  bool ok = true;
  if (EqualsIgnoreCase(rest, "inf") || EqualsIgnoreCase(rest, "infinity")) {
    value = HUGE_VAL;
  } else if (EqualsIgnoreCase(rest, "nan")) {
    value = std::nan("");
  } else {
    Str clean;
    const bool has_int = ReadDigits(s, &i, &clean);
    bool has_frac = false;
    if (i < s.size() && s[i] == '.') {
      clean.push_back('.');
      ++i;
      has_frac = ReadDigits(s, &i, &clean);
    }
    ok = has_int || has_frac;
    if (ok && i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
      clean.push_back('e');
      ++i;
      if (i < s.size() && (s[i] == '+' || s[i] == '-')) clean.push_back(s[i++]);
      ok = ReadDigits(s, &i, &clean);
    }
    ok = ok && i == s.size();
    if (ok) value = std::strtod(clean.c_str(), nullptr);
  }
  if (!ok) {
    Fatal("ValueError", "could not convert string to float: " + Repr(original));
  }
  return negative ? -value : value;
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int ToInt(const Int& x) { return x; }
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_16_CONVERSION_H_
