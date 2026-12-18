// ---------------------------------------------------------------------------
// Numbers
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_NUMBERS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_NUMBERS_H_
#include "prelude.h"
#include "int_arith.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

inline int64_t FloorDiv(int64_t a, int64_t b) {
  if (b == 0) Fatal("ZeroDivisionError", "integer division or modulo by zero");
  if (b == -1) return INeg(a);  // INT64_MIN / -1 is undefined in C++
  int64_t q = a / b;
  if ((a % b != 0) && ((a < 0) != (b < 0))) --q;
  return q;
}

inline int64_t Mod(int64_t a, int64_t b) {
  if (b == 0) Fatal("ZeroDivisionError", "integer modulo by zero");
  if (b == -1) return 0;
  int64_t r = a % b;
  if (r != 0 && ((r < 0) != (b < 0))) r += b;
  return r;
}

// Constant divisor variants. The divisor is a template parameter so that the
// compiler replaces the division with a multiplication and drops the checks
// that a runtime divisor would need.
template <int64_t B>
__attribute__((always_inline)) inline int64_t FloorDivK(int64_t a) {
  if constexpr (B == 0) {
    Fatal("ZeroDivisionError", "integer division or modulo by zero");
    return 0;
  } else if constexpr (B == -1) {
    return INeg(a);  // INT64_MIN / -1 is undefined in C++
  } else {
    int64_t q = a / B;
    if constexpr (B > 0) {
      if (a % B != 0 && a < 0) --q;
    } else {
      if (a % B != 0 && a > 0) --q;
    }
    return q;
  }
}

template <int64_t B>
__attribute__((always_inline)) inline int64_t ModK(int64_t a) {
  if constexpr (B == 0) {
    Fatal("ZeroDivisionError", "integer modulo by zero");
    return 0;
  } else if constexpr (B == -1) {
    return 0;
  } else {
    int64_t r = a % B;
    if constexpr (B > 0) {
      if (r < 0) r += B;
    } else {
      if (r > 0) r += B;
    }
    return r;
  }
}

struct FloatRemainder {
  double magnitude;
  bool needs_borrow;
};

inline FloatRemainder FloatRemainderParts(double a, double b) {
  const double magnitude = std::fmod(std::abs(a), std::abs(b));
  return {magnitude, magnitude > 0.0 && std::signbit(a) != std::signbit(b)};
}

inline double FloorDiv(double a, double b) {
  if (b == 0.0) Fatal("ZeroDivisionError", "float floor division by zero");
  const auto [magnitude, borrow] = FloatRemainderParts(a, b);
  // Removing the remainder first avoids treating a rounded a / b as exact.
  double estimate = (a - std::copysign(magnitude, a)) / b;
  if (borrow) estimate -= 1.0;
  if (estimate == 0.0) return std::copysign(0.0, a / b);

  // The estimate is already close to an integer. Split it to correct
  // floating-point drift, choosing the lower integer in case of a tie.
  double integral;
  const double fraction = std::modf(estimate, &integral);
  if (fraction > 0.5) return integral + 1.0;
  if (fraction <= -0.5) return integral - 1.0;
  return integral == 0.0 ? 0.0 : integral;
}

inline double Mod(double a, double b) {
  if (b == 0.0) Fatal("ZeroDivisionError", "float modulo");
  const auto [magnitude, borrow] = FloatRemainderParts(a, b);
  return std::copysign(borrow ? std::abs(b) - magnitude : magnitude, b);
}

// int / int (true division). The message differs from float division.
inline double Div(double a, double b) {
  if (b == 0.0) Fatal("ZeroDivisionError", "division by zero");
  return a / b;
}

// float / float, or a mix of int and float.
inline double FloatDiv(double a, double b) {
  if (b == 0.0) Fatal("ZeroDivisionError", "float division by zero");
  return a / b;
}

inline double RealPow(double base, double exp) { return std::pow(base, exp); }

inline double FloatPow(double base, double exp) {
  if (base == 0.0 && exp < 0.0)
    Fatal("ZeroDivisionError", "0.0 cannot be raised to a negative power");
  return RealPow(base, exp);
}

inline int64_t IntPow(int64_t base, int64_t exp) {
  if (exp < 0) {
    Fatal("ValueError",
          "negative exponent is not supported (the result would be float)");
  }
  int64_t result = 1;
  while (exp > 0) {
    if (exp & 1) result = IMul(result, base);
    exp >>= 1;
    if (exp > 0)
      base = IMul(
          base, base);  // not after the last bit: the square would not be used
  }
  return result;
}

inline int64_t Abs(int64_t x) { return x < 0 ? INeg(x) : x; }
inline double Abs(double x) { return std::fabs(x); }

// Rounds half to even, like Python's round().
inline Int Round(double x) { return DoubleToInt(std::nearbyint(x)); }

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_NUMBERS_H_
