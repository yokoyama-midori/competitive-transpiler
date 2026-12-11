// Int division operations (out-of-line wrappers; selected when //, %,
// a constant divisor, or true division is used with promote).
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_INT_PROMOTE_DIV_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_INT_PROMOTE_DIV_H_
#include "int_promote.h"

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
namespace pyrt {

__attribute__((always_inline)) inline Int FloorDiv(const Int& a, const Int& b) {
  if (b.is_zero())
    Fatal("ZeroDivisionError", "integer division or modulo by zero");
  return a / b;
}
__attribute__((always_inline)) inline Int Mod(const Int& a, const Int& b) {
  if (b.is_zero()) Fatal("ZeroDivisionError", "integer modulo by zero");
  return a % b;
}

// a / b (true division of integers). A correctly rounded double as in Python
// (dividing as double first gives a wrong last digit above 2^53).
inline double TrueDiv(const Int& a, const Int& b) {
  if (b.is_zero()) Fatal("ZeroDivisionError", "division by zero");
  if (a.is_small() && b.is_small()) {
    const int64_t x = a.to_i64(), y = b.to_i64();
    const int64_t lim = int64_t(1) << 53;
    if (x > -lim && x < lim && y > -lim && y < lim)
      return static_cast<double>(x) / static_cast<double>(y);
  }
  if (a.is_zero()) return b.sign() < 0 ? -0.0 : 0.0;
  const bool neg = (a.sign() < 0) != (b.sign() < 0);
  Int x = abs(a), y = abs(b);
  const int64_t shift =
      56 + static_cast<int64_t>(y.bit_length()) -
      static_cast<int64_t>(x.bit_length());  // quotient has 56+ bits
  if (shift > 0)
    x = x << Int(shift);
  else if (shift < 0)
    y = y << Int(-shift);
  Int q, r;
  Int::floordivmod(x, y, q, r);
  const Int qq =
      (q << Int(1)) +
      Int(r.is_zero() ? 0 : 1);  // record a nonzero remainder in the lowest bit
                                 // (to round in the right direction)
  const double d =
      qq.to_double();  // round a 56+-bit integer to the nearest double
  const int e = static_cast<int>(
      std::max<int64_t>(-100000, std::min<int64_t>(100000, -(shift + 1))));
  const double res = std::ldexp(d, e);
  if (std::isinf(res))
    Fatal("OverflowError", "integer division result too large for a float");
  return neg ? -res : res;
}

// // and % by a constant k (nonzero int64_t). Marked inline so k is visible as
// a constant (the compiler can turn division into multiplication). The fast
// path is used only for small a.
__attribute__((always_inline)) inline Int FloorDivK(const Int& a, int64_t k) {
  if (a.is_small()) {
    const int64_t x = a.to_i64();
    int64_t q = x / k;
    if ((x % k != 0) && ((x < 0) != (k < 0))) --q;
    return Int(q);
  }
  return FloorDiv(a, Int(k));
}
__attribute__((always_inline)) inline Int ModK(const Int& a, int64_t k) {
  if (a.is_small()) {
    const int64_t x = a.to_i64();
    int64_t r = x % k;
    if (r != 0 && ((r < 0) != (k < 0))) r += k;
    return Int(r);
  }
  return Mod(a, Int(k));
}

}  // namespace pyrt
#endif  // COMPETITIVE_TRANSPILER_INT_PROMOTE

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_INT_PROMOTE_DIV_H_
