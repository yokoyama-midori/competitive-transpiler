// math.gcd / math.lcm
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MATH_GCD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MATH_GCD_H_
#include <array>
#include <cstring>
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif
#include "bigint_numtheory.h"

namespace pyrt {

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int GcdOf(
    const Int& a,
    const Int& b);  // Defined at the end of this file (before Gcd and Lcm
                    // templates so they can find the Int overload).
inline Int LcmOf(const Int& a, const Int& b);
#endif

inline int64_t GcdOf(int64_t a, int64_t b) {
  if (a < 0) a = -a;
  if (b < 0) b = -b;
  while (b != 0) {
    int64_t t = a % b;
    a = b;
    b = t;
  }
  return a;
}

template <typename... Args>
Int Gcd(Args... args) {
  Int result = 0;
  ((result = GcdOf(result, args)), ...);
  return result;
}

inline int64_t LcmOf(int64_t a, int64_t b) {
  if (a == 0 || b == 0) return 0;
  if (a < 0) a = -a;
  if (b < 0) b = -b;
  return a / GcdOf(a, b) * b;
}

template <typename... Args>
Int Lcm(Args... args) {
  Int result = 1;
  ((result = LcmOf(result, args)), ...);
  return result;
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int GcdOf(const Int& a, const Int& b) { return Int::gcd(a, b); }
inline Int LcmOf(const Int& a, const Int& b) {
  if (a.is_zero() || b.is_zero()) return Int();
  return abs(a / Int::gcd(a, b) * b);
}
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MATH_GCD_H_
