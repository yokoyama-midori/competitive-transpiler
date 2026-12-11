// pow() with a modulus
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MATH_POWMOD_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MATH_POWMOD_H_
#include <array>
#include <cstring>
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

// pow(base, exp, mod), including a negative exp (modular inverse).
inline int64_t PowMod(int64_t base, int64_t exp, int64_t mod) {
  if (mod == 0) Fatal("ValueError", "pow() 3rd argument cannot be 0");
  const __int128 m = mod < 0 ? -static_cast<__int128>(mod) : mod;
  __int128 b = base % m;
  if (b < 0) b += m;
  if (exp < 0) {
    // Extended Euclid: find b^-1 mod m.
    __int128 r0 = m, r1 = b, t0 = 0, t1 = 1;
    while (r1 != 0) {
      __int128 q = r0 / r1;
      __int128 r2 = r0 - q * r1;
      __int128 t2 = t0 - q * t1;
      r0 = r1;
      r1 = r2;
      t0 = t1;
      t1 = t2;
    }
    if (r0 != 1) {
      Fatal("ValueError", "base is not invertible for the given modulus");
    }
    b = t0 % m;
    if (b < 0) b += m;
    exp = -exp;
  }
  __int128 result = 1 % m;
  while (exp > 0) {
    if (exp & 1) result = result * b % m;
    b = b * b % m;
    exp >>= 1;
  }
  if (mod < 0 && result != 0) result -= m;
  return static_cast<int64_t>(result);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int PowMod(const Int& base, const Int& exp, const Int& mod) {
  if (mod.is_zero()) Fatal("ValueError", "pow() 3rd argument cannot be 0");
  return Int::powmod(base, exp, mod);
}
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MATH_POWMOD_H_
