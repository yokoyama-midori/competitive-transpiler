// BigInt power operations (out-of-line definitions; included when
// ** or pow(..., mod) is used with --int-overflow=promote).
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_POW_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_POW_H_
#include "bigint.h"

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
namespace pyrt {
namespace big {

BigInt BigInt::pow(const BigInt& base, const BigInt& e) {  // e >= 0
  BigInt r(1), b = base;
  size_t n = e.bit_length();
  for (size_t i = 0; i < n; i++) {
    if ((e.mag[i / 32] >> (i % 32)) & 1) r = r * b;
    if (i + 1 < n) b = b * b;
  }
  return r;
}

// Extended Euclid: inverse of a modulo |m| (a value in [0, |m|)), or
// std::domain_error
BigInt BigInt::modinv(const BigInt& a, const BigInt& m) {
  BigInt M = abs(m), r0 = M, r1 = a % M, s0(0), s1(1);
  while (!r1.is_zero()) {
    BigInt q = r0 / r1;
    BigInt r2 = r0 - q * r1, s2 = s0 - q * s1;
    r0 = std::move(r1);
    r1 = std::move(r2);
    s0 = std::move(s1);
    s1 = std::move(s2);
  }
  if (!(r0 == BigInt(1)))
    PyRaise("ValueError: base is not invertible for the given modulus");
  return s0 % M;
}

BigInt BigInt::powmod(const BigInt& base, const BigInt& e,
                      const BigInt& m) {  // pow(base, e, m)
  if (m.is_zero()) PyRaise("ValueError: pow() 3rd argument cannot be 0");
  BigInt b = base % m, ee = e;
  if (e.neg) {
    b = modinv(b, m) % m;
    ee = -e;
  }
  BigInt r = BigInt(1) % m;
  size_t n = ee.bit_length();
  for (size_t i = 0; i < n; i++) {
    if ((ee.mag[i / 32] >> (i % 32)) & 1) r = (r * b) % m;
    if (i + 1 < n) b = (b * b) % m;
  }
  return r;
}

Int Int::pow(const Int& a, const Int& e) {  // e >= 0
  if (e.sign() < 0) PyRaise("ValueError: negative exponent");
  BigInt t1, t2;
  if (a.small() && (a.sv() == 0 || a.sv() == 1))
    return e.is_zero() ? Int(1) : a;
  if (!e.small()) PyRaise("OverflowError: exponent too large");
  return Int(BigInt::pow(a.big(t1), e.big(t2)));
}

Int Int::powmod(const Int& a, const Int& e, const Int& m) {
  // For a positive modulus fitting 63 bits and a nonnegative 64-bit exponent,
  // compute with 128-bit products (without creating a BigInt)
  if (m.fits_i64() && m.sign() > 0 && e.fits_i64() && e.sign() >= 0) {
    const u64 mod = static_cast<u64>(m.to_i64());
    u64 base = static_cast<u64>((a % m).to_i64());  // 0 <= base < mod
    u64 exp = static_cast<u64>(e.to_i64());
    if (mod & 1) {  // odd modulus: Montgomery multiplication (avoids 128-bit
                    // remainders)
      u64 inv =
          mod;  // mod^-1 mod 2^64 (double the bit count by Newton iteration)
      for (int i = 0; i < 6; i++) inv *= 2 - mod * inv;
      const u64 ninv = 0 - inv;  // -mod^-1 mod 2^64
      auto redc = [&](u128 t) -> u64 {
        const u64 mm = static_cast<u64>(t) * ninv;
        u64 u = static_cast<u64>((t + static_cast<u128>(mm) * mod) >> 64);
        return u >= mod ? u - mod : u;
      };
      u64 bm = static_cast<u64>((static_cast<u128>(base) << 64) %
                                mod);  // base * R mod mod
      u64 rm = static_cast<u64>((static_cast<u128>(1) << 64) %
                                mod);  // 1 * R mod mod
      while (exp) {
        if (exp & 1) rm = redc(static_cast<u128>(rm) * bm);
        exp >>= 1;
        if (exp) bm = redc(static_cast<u128>(bm) * bm);
      }
      return Int(static_cast<i64>(redc(rm)));
    }
    u64 result = 1 % mod;
    while (exp) {
      if (exp & 1)
        result = static_cast<u64>(static_cast<u128>(result) * base % mod);
      exp >>= 1;
      if (exp) base = static_cast<u64>(static_cast<u128>(base) * base % mod);
    }
    return Int(static_cast<i64>(result));
  }
  BigInt t1, t2, t3;
  return Int(BigInt::powmod(a.big(t1), e.big(t2), m.big(t3)));
}

}  // namespace big

inline Int IntPow(const Int& base, const Int& exp) {
  if (exp.sign() < 0)
    Fatal("ValueError",
          "negative exponent is not supported (the result would be float)");
  if (!exp.is_small()) {
    if (base.is_small() && (base.to_i64() == 0 || base.to_i64() == 1))
      return base;
    Fatal("OverflowError", "exponent too large");
  }
  return Int::pow(base, exp);
}

}  // namespace pyrt
#endif  // COMPETITIVE_TRANSPILER_INT_PROMOTE

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_BIGINT_POW_H_
