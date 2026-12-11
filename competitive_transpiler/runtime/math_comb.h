// math.isqrt / factorial / comb / perm
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MATH_COMB_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MATH_COMB_H_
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

inline int64_t ISqrt(int64_t n) {
  if (n < 0) Fatal("ValueError", "isqrt() argument must be nonnegative");
  int64_t r = static_cast<int64_t>(std::sqrt(static_cast<double>(n)));
  while (r > 0 && r > n / r) --r;
  while ((r + 1) <= n / (r + 1)) ++r;
  return r;
}

inline int64_t Factorial(int64_t n) {
  if (n < 0) Fatal("ValueError", "factorial() not defined for negative values");
  int64_t result = 1;
  for (int64_t i = 2; i <= n; ++i) result = IMul(result, i);
  return result;
}

inline int64_t Comb(int64_t n, int64_t k) {
  if (n < 0) Fatal("ValueError", "n must be a non-negative integer");
  if (k < 0) Fatal("ValueError", "k must be a non-negative integer");
  if (k > n) return 0;
  k = std::min(k, n - k);
  __int128 result = 1;
  for (int64_t i = 1; i <= k; ++i) result = result * (n - k + i) / i;
#ifndef COMPETITIVE_TRANSPILER_INT_WRAP
  if (result > INT64_MAX) IntOverflow();
#endif
  return static_cast<int64_t>(result);
}

inline int64_t Perm(int64_t n, int64_t k) {
  if (n < 0) Fatal("ValueError", "n must be a non-negative integer");
  if (k < 0) Fatal("ValueError", "k must be a non-negative integer");
  if (k > n) return 0;
  int64_t result = 1;
  for (int64_t i = 0; i < k; ++i) result = IMul(result, n - i);
  return result;
}

inline int64_t Perm(int64_t n) { return Perm(n, n); }

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int ISqrt(const Int& n) {
  if (n.sign() < 0) Fatal("ValueError", "isqrt() argument must be nonnegative");
  return Int::isqrt(n);
}
inline Int Factorial(const Int& n) {
  if (n.sign() < 0)
    Fatal("ValueError", "factorial() not defined for negative values");
  int64_t m = IdxOf(n);
  Int result = 1;
  for (int64_t i = 2; i <= m; ++i) result = result * Int(i);
  return result;
}
inline Int Comb(const Int& n, const Int& k0) {
  if (n.sign() < 0) Fatal("ValueError", "n must be a non-negative integer");
  if (k0.sign() < 0) Fatal("ValueError", "k must be a non-negative integer");
  if (k0 > n) return Int();
  Int k = (n - k0 < k0) ? n - k0 : k0;
  int64_t kk = IdxOf(k);
  Int result = 1;
  for (int64_t i = 1; i <= kk; ++i) result = result * (n - k + Int(i)) / Int(i);
  return result;
}
inline Int Perm(const Int& n, const Int& k0) {
  if (n.sign() < 0) Fatal("ValueError", "n must be a non-negative integer");
  if (k0.sign() < 0) Fatal("ValueError", "k must be a non-negative integer");
  if (k0 > n) return Int();
  int64_t kk = IdxOf(k0);
  Int result = 1;
  for (int64_t i = 0; i < kk; ++i) result = result * (n - Int(i));
  return result;
}
inline Int Perm(const Int& n) { return Perm(n, n); }
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MATH_COMB_H_
