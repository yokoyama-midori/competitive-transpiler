// ---------------------------------------------------------------------------
// String to float conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_TO_FLOAT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_TO_FLOAT_H_
#include "prelude.h"
#include "conversion.h"
#include "to_str.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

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

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_TO_FLOAT_H_
