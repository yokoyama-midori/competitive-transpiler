// ---------------------------------------------------------------------------
// Floating-point string conversion: the shortest representation that
// round-trips, in Python's format.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_FLOAT_STR_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_FLOAT_STR_H_
#include <charconv>
#include "prelude.h"

namespace rt {

inline std::string FloatRepr(double x) {
  if (std::isnan(x)) return "nan";
  if (std::isinf(x)) return x < 0 ? "-inf" : "inf";
  if (x == 0.0) return std::signbit(x) ? "-0.0" : "0.0";
  char buf[64];
  auto res =
      std::to_chars(buf, buf + sizeof buf, x, std::chars_format::scientific);
  std::string s(buf, res.ptr);
  const bool negative = s[0] == '-';
  if (negative) s.erase(0, 1);
  const size_t epos = s.find('e');
  const int exp10 = std::atoi(s.c_str() + epos + 1);
  std::string digits;
  for (size_t i = 0; i < epos; ++i) {
    if (s[i] != '.') digits += s[i];
  }
  const int decpt = exp10 + 1;
  const int ndigits = static_cast<int>(digits.size());
  std::string out;
  if (decpt > 16 || decpt <= -4) {
    out += digits[0];
    if (ndigits > 1) {
      out += '.';
      out += digits.substr(1);
    }
    const int e = decpt - 1;
    out += 'e';
    out += e < 0 ? '-' : '+';
    const int abs_e = e < 0 ? -e : e;
    if (abs_e < 10) out += '0';
    out += std::to_string(abs_e);
  } else if (decpt <= 0) {
    out = "0." + std::string(static_cast<size_t>(-decpt), '0') + digits;
  } else if (decpt >= ndigits) {
    out =
        digits + std::string(static_cast<size_t>(decpt - ndigits), '0') + ".0";
  } else {
    out = digits.substr(0, static_cast<size_t>(decpt)) + "." +
          digits.substr(static_cast<size_t>(decpt));
  }
  return negative ? "-" + out : out;
}

inline std::string ToStr(double value) { return FloatRepr(value); }
inline std::string Repr(double value) { return FloatRepr(value); }

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_FLOAT_STR_H_
