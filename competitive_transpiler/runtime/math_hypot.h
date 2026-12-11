// math.hypot / dist / isclose
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MATH_HYPOT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MATH_HYPOT_H_
#include <array>
#include <cstring>
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

// Scale by a power of two before summing squares. Use a wider accumulator
// where the compiler supports one, and round to double after restoring scale.
inline double VectorNorm(const std::vector<double>& vec, double max,
                         bool found_nan) {
  if (std::isinf(max)) return max;
  if (found_nan) return std::numeric_limits<double>::quiet_NaN();
  if (max == 0.0 || vec.size() <= 1) return max;

#if defined(__SIZEOF_FLOAT128__)
  using Wide = __float128;
#else
  using Wide = long double;
#endif
  const int exponent = std::ilogb(max);
  const Wide unit = static_cast<Wide>(std::ldexp(1.0L, exponent));
  Wide sum = 0, correction = 0;
  for (double v : vec) {
    const Wide scaled = static_cast<Wide>(v) / unit;
    const Wide term = scaled * scaled;
    const Wide addend = term - correction;
    const Wide next = sum + addend;
    correction = (next - sum) - addend;
    sum = next;
  }
  Wide root = static_cast<Wide>(std::sqrt(static_cast<long double>(sum)));
  // Refine the library square-root estimate at the accumulator's precision.
  root = (root + (sum - correction) / root) * static_cast<Wide>(0.5);
  return static_cast<double>(root * unit);
}

template <typename... Args>
inline double MathHypot(Args... args) {
  std::vector<double> vec{std::fabs(static_cast<double>(args))...};
  double max = 0.0;
  bool nan = false;
  for (double v : vec) {
    if (std::isnan(v)) nan = true;
    if (v > max) max = v;
  }
  return VectorNorm(vec, max, nan);
}

inline bool MathIsClose(double a, double b, double rel_tol, double abs_tol) {
  if (rel_tol < 0.0 || abs_tol < 0.0)
    Fatal("ValueError", "tolerances must be non-negative");
  if (a == b) return true;
  const double diff = std::fabs(a - b);
  return diff <=
         std::max(rel_tol * std::max(std::fabs(a), std::fabs(b)), abs_tol);
}

// math.dist(p, q): distance between two points (list or tuple)
template <typename P, typename Q>
double MathDist(const P& p, const Q& q) {
  const auto& pv = p.vec();
  const auto& qv = q.vec();
  if (pv.size() != qv.size())
    Fatal("ValueError", "both points must have the same number of dimensions");
  std::vector<double> vec;
  double max = 0.0;
  bool nan = false;
  for (size_t i = 0; i < pv.size(); ++i) {
    const double d =
        std::fabs(static_cast<double>(pv[i]) - static_cast<double>(qv[i]));
    if (std::isnan(d)) nan = true;
    if (d > max) max = d;
    vec.push_back(d);
  }
  return VectorNorm(vec, max, nan);
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MATH_HYPOT_H_
