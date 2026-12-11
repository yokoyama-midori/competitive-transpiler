// math (float functions)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MATH_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MATH_H_
#include <array>
#include <cstring>
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

inline double Sqrt(double x) {
  if (x < 0) DomainError();
  return std::sqrt(x);
}

inline double Log(double x) {
  if (x <= 0) DomainError();
  return std::log(x);
}

inline double Log(double x, double base) {
  if (base <= 0) DomainError();
  double denominator = Log(base);
  if (denominator == 0.0) Fatal("ZeroDivisionError", "float division by zero");
  return Log(x) / denominator;
}

inline double Log2(double x) {
  if (x <= 0) DomainError();
  return std::log2(x);
}

inline double Log10(double x) {
  if (x <= 0) DomainError();
  return std::log10(x);
}

inline Int Floor(double x) { return DoubleToInt(std::floor(x)); }
inline Int Ceil(double x) { return DoubleToInt(std::ceil(x)); }
inline Int Trunc(double x) { return DoubleToInt(std::trunc(x)); }

// math.modf(x): (fractional part, integer part), both float with the sign of x
inline std::tuple<double, double> MathModf(double x) {
  double ipart;
  const double frac = std::modf(x, &ipart);
  return {frac, ipart};
}

// float.is_integer(): finite and equal to its truncation (inf/NaN are False).
inline bool FloatIsInteger(double x) {
  return std::isfinite(x) && std::trunc(x) == x;
}

// float.hex(): hexadecimal floating-point string, as in CPython.
inline Str FloatHex(double x) {
  if (std::isnan(x)) return "nan";
  if (std::isinf(x)) return x < 0 ? "-inf" : "inf";
  uint64_t bits = 0;
  std::memcpy(&bits, &x, sizeof(bits));
  const bool neg = (bits >> 63) != 0;
  const int exp = static_cast<int>((bits >> 52) & 0x7ff);
  const uint64_t frac = bits & ((1ULL << 52) - 1);
  const auto hexdigits = [](uint64_t v, int n) {
    const char* digits = "0123456789abcdef";
    Str s;
    for (int i = n - 1; i >= 0; --i) s.push_back(digits[(v >> (4 * i)) & 0xf]);
    return s;
  };
  Str out = neg ? "-0x" : "0x";
  if (exp == 0 && frac == 0) return out + "0.0p+0";
  if (exp == 0) return out + "0." + hexdigits(frac, 13) + "p-1022";
  const int e = exp - 1023;
  out += "1." + hexdigits(frac, 13) + "p";
  out += e >= 0 ? "+" : "-";
  out += std::to_string(e >= 0 ? e : -e);
  return out;
}

// float.as_integer_ratio(): exact (numerator, denominator) in lowest terms.
inline std::tuple<Int, Int> FloatAsIntegerRatio(double x) {
  if (std::isnan(x))
    Fatal("ValueError", "cannot convert float NaN to integer ratio");
  if (std::isinf(x))
    Fatal("OverflowError", "cannot convert float infinity to integer ratio");
  if (x == 0.0) return {Int(0), Int(1)};
  int e = 0;
  const double m = std::frexp(x, &e);
  uint64_t mant = static_cast<uint64_t>(std::ldexp(std::fabs(m), 53));
  int k = e - 53;  // |x| == mant * 2^k
  while ((mant & 1) == 0) {
    mant >>= 1;
    ++k;
  }
  Int num = Int(static_cast<int64_t>(mant));
  Int den = Int(1);
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  if (k >= 0)
    num = IShl(num, Int(k));
  else
    den = IShl(den, Int(-k));
#else
  const auto shift_left = [](int64_t v, int shift) {
    if (shift >= 63 || v > (INT64_MAX >> shift))
      Fatal("OverflowError", "as_integer_ratio result too large for int");
    return static_cast<int64_t>(v << shift);
  };
  if (k >= 0)
    num = Int(shift_left(static_cast<int64_t>(num), k));
  else
    den = Int(shift_left(1, -k));
#endif
  if (x < 0) num = -num;
  return {num, den};
}

// math.erf, math.erfc: when the argument is constant, g++
// must not compute at compile time (with correctly rounded values), so go
// through volatile (CPython computes with libm at runtime, so the last digit
// may differ).
inline double MathErf(double x) {
  volatile double v = x;
  return std::erf(v);
}
inline double MathErfc(double x) {
  volatile double v = x;
  return std::erfc(v);
}

inline double MathPow(double x, double y) {
  if (x == 0.0 && y < 0) DomainError();
  if (x < 0 && std::isfinite(y) && y != std::floor(y)) DomainError();
  return std::pow(x, y);
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MATH_H_
