// BigInt gcd and integer square root (out-of-line definitions;
// included when math.gcd or math.isqrt is used with promote).
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_NUMTHEORY_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_NUMTHEORY_H_
#include "bigint.h"

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
namespace pyrt {
namespace big {

BigInt BigInt::gcd(BigInt a, BigInt b) {
  a.neg = b.neg = false;
  while (!b.is_zero()) {
    BigInt t = a % b;
    a = std::move(b);
    b = std::move(t);
  }
  return a;
}

BigInt BigInt::isqrt(const BigInt& a) {  // a >= 0
  if (a.is_zero()) return BigInt();
  BigInt x = BigInt(1) << ((a.bit_length() + 1) / 2);
  for (;;) {
    BigInt y = (x + a / x) >> 1;
    if (y >= x) return x;
    x = std::move(y);
  }
}

Int Int::gcd(const Int& a, const Int& b) {
  // If it fits in 64 bits, use binary Euclid (without creating a BigInt)
  if (a.fits_i64() && b.fits_i64()) {
    const i64 x = a.to_i64(), y = b.to_i64();
    u64 u = x < 0 ? (u64(0) - static_cast<u64>(x)) : static_cast<u64>(x);
    u64 v = y < 0 ? (u64(0) - static_cast<u64>(y)) : static_cast<u64>(y);
    if (u == 0) return from_u64_value(v);
    if (v == 0) return from_u64_value(u);
    const int shift = __builtin_ctzll(u | v);
    u >>= __builtin_ctzll(u);
    while (v != 0) {
      v >>= __builtin_ctzll(v);
      if (u > v) std::swap(u, v);
      v -= u;
    }
    return from_u64_value(u << shift);
  }
  BigInt t1, t2;
  return Int(BigInt::gcd(a.big(t1), b.big(t2)));
}

Int Int::isqrt(const Int& a) {
  BigInt t;
  return Int(BigInt::isqrt(a.big(t)));
}

}  // namespace big

// (x >> k) & 1 (when codegen detects this form; no allocation).
inline Int BitAt(const Int& x, const Int& k) { return x.bit_at(k); }

}  // namespace pyrt
#endif  // COMPETITIVE_TRANSPILER_INT_PROMOTE

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_NUMTHEORY_H_
