// ---------------------------------------------------------------------------
// Integer arithmetic. Python integers have no limit; here they have 64 bits.
// By default a result that does not fit raises OverflowError (CPython has no
// such error: the program would continue with a larger integer). Defining
// COMPETITIVE_TRANSPILER_INT_WRAP (competitive_transpiler --int-overflow=wrap)
// selects the unchecked behavior instead: the result wraps around in two's
// complement.

// The type representing Python int. With --int-overflow=promote, 00b_bigint
// makes it an arbitrary-precision class.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_03_INT_ARITH_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_03_INT_ARITH_H_
#include "00_prelude.h"
#include "02_repr_basic.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "00b_bigint.h"
#include "00c_int_promote.h"
#endif

namespace pyrt {

#ifndef COMPETITIVE_TRANSPILER_INT_PROMOTE
using Int = int64_t;
// Promote mode checks that the integer fits in int64_t (see 00c_int_promote.h).
inline int64_t IdxOf(int64_t x) { return x; }

// Runtime arguments for indices, counts, and positions use Int in promote mode.
using Idx = int64_t;
#endif

// Type-family checks. With promote,
// Int (a class) is treated as an integer and number (std::is_integral_v
// does not consider classes integral).
template <typename T>
inline constexpr bool IsNum = std::is_arithmetic_v<T> || std::is_same_v<T, Int>;
template <typename T>
inline constexpr bool IsInt = std::is_integral_v<T> || std::is_same_v<T, Int>;

[[noreturn]] inline void IntOverflow() {
  Fatal("OverflowError",
        "integer overflow (competitive_transpiler supports only 64-bit "
        "integers; Python would continue with a larger integer)");
}

inline int64_t IAdd(int64_t a, int64_t b) {
#ifdef COMPETITIVE_TRANSPILER_INT_WRAP
  return static_cast<int64_t>(static_cast<uint64_t>(a) +
                              static_cast<uint64_t>(b));
#else
  int64_t r;
  if (__builtin_add_overflow(a, b, &r)) IntOverflow();
  return r;
#endif
}

inline int64_t ISub(int64_t a, int64_t b) {
#ifdef COMPETITIVE_TRANSPILER_INT_WRAP
  return static_cast<int64_t>(static_cast<uint64_t>(a) -
                              static_cast<uint64_t>(b));
#else
  int64_t r;
  if (__builtin_sub_overflow(a, b, &r)) IntOverflow();
  return r;
#endif
}

inline int64_t IMul(int64_t a, int64_t b) {
#ifdef COMPETITIVE_TRANSPILER_INT_WRAP
  return static_cast<int64_t>(static_cast<uint64_t>(a) *
                              static_cast<uint64_t>(b));
#else
  int64_t r;
  if (__builtin_mul_overflow(a, b, &r)) IntOverflow();
  return r;
#endif
}

inline int64_t INeg(int64_t a) { return ISub(0, a); }

// a << n and a >> n. A negative shift count is a ValueError, like in Python.
inline int64_t IShl(int64_t a, int64_t n) {
  if (n < 0) Fatal("ValueError", "negative shift count");
  if (a == 0) return 0;
#ifdef COMPETITIVE_TRANSPILER_INT_WRAP
  return n >= 64 ? 0 : static_cast<int64_t>(static_cast<uint64_t>(a) << n);
#else
  if (n >= 64) IntOverflow();
  int64_t r = static_cast<int64_t>(static_cast<uint64_t>(a) << n);
  if ((r >> n) != a) IntOverflow();
  return r;
#endif
}

inline int64_t IShr(int64_t a, int64_t n) {
  if (n < 0) Fatal("ValueError", "negative shift count");
  if (n >= 64) return a < 0 ? -1 : 0;
  return a >> n;
}

// float -> int (math.floor, int(x), round(x), ...).
inline Int DoubleToInt(double x) {
  if (std::isnan(x)) Fatal("ValueError", "cannot convert float NaN to integer");
  if (std::isinf(x))
    Fatal("OverflowError", "cannot convert float infinity to integer");
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  return Int::from_double(std::trunc(x));
#else
  if (x >= 9223372036854775808.0 || x < -9223372036854775808.0) {
#ifdef COMPETITIVE_TRANSPILER_INT_WRAP
    return INT64_MIN;
#else
    IntOverflow();
#endif
  }
  return static_cast<Int>(x);
#endif
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_03_INT_ARITH_H_
