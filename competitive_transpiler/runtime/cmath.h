// ---------------------------------------------------------------------------
// cmath: complex elementary functions. Arguments may be int, bool, float, or
// complex; int, bool, and float arguments are converted to a complex number
// with a zero imaginary part by ToComplex (in complex.h). The functions that
// CPython reports as OverflowError (finite arguments whose result overflows)
// and its domain errors for log, log10, atan, and atanh, as well as its
// special results for infinite and NaN arguments where the std::complex
// functions differ, are checked here; otherwise the corresponding
// std::complex functions are used directly.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_CMATH_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_CMATH_H_
#include <complex>
#include "prelude.h"
#include "complex.h"
#include "exceptions.h"

namespace rt {

// An entire function of a finite argument is finite, so a non-finite
// component of the result means the value overflowed.
inline void CmathCheckFinite(const Complex& z, const Complex& r) {
  if (std::isfinite(z.real()) && std::isfinite(z.imag()) &&
      !(std::isfinite(r.real()) && std::isfinite(r.imag()))) {
    Fatal("OverflowError", "math range error");
  }
}

inline Complex CmathExp(const Complex& z) {
  if (std::isinf(z.imag()) && !std::isnan(z.real())) {
    if (std::isinf(z.real()) && z.real() < 0) return {0.0, 0.0};
    DomainError();
  }
  Complex r = std::exp(z);
  CmathCheckFinite(z, r);
  return r;
}

inline Complex CmathSin(const Complex& z) {
  if (std::isinf(z.real()) && !std::isnan(z.imag())) DomainError();
  if (std::isnan(z.real())) {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    if (z.imag() == 0.0) return {nan, -0.0};
    if (std::isinf(z.imag())) {
      return {nan, -std::numeric_limits<double>::infinity()};
    }
  }
  Complex r = std::sin(z);
  CmathCheckFinite(z, r);
  return r;
}

inline Complex CmathCos(const Complex& z) {
  if (std::isinf(z.real()) && !std::isnan(z.imag())) DomainError();
  Complex r = std::cos(z);
  CmathCheckFinite(z, r);
  return r;
}

inline Complex CmathSinh(const Complex& z) {
  if (std::isinf(z.imag()) && !std::isnan(z.real())) DomainError();
  Complex r = std::sinh(z);
  CmathCheckFinite(z, r);
  return r;
}

inline Complex CmathCosh(const Complex& z) {
  if (std::isinf(z.imag()) && !std::isnan(z.real())) DomainError();
  Complex r = std::cosh(z);
  CmathCheckFinite(z, r);
  return r;
}

inline Complex CmathTan(const Complex& z) {
  if (std::isinf(z.real()) && std::isfinite(z.imag())) DomainError();
  if (std::isinf(z.real()) && std::isinf(z.imag())) {
    return {0.0, std::copysign(1.0, z.imag())};
  }
  if (std::isnan(z.real()) && z.imag() == 0.0) {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    return {nan, nan};
  }
  return std::tan(z);
}

inline Complex CmathTanh(const Complex& z) {
  if (std::isinf(z.imag()) && std::isfinite(z.real())) DomainError();
  if (std::isinf(z.real()) && std::isinf(z.imag())) {
    return {std::copysign(1.0, z.real()), 0.0};
  }
  if (z.real() == 0.0 && std::isnan(z.imag())) {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    return {nan, nan};
  }
  return std::tanh(z);
}

inline Complex CmathAsin(const Complex& z) {
  if (std::isinf(z.real()) && std::isnan(z.imag())) {
    return {std::numeric_limits<double>::quiet_NaN(),
            -std::numeric_limits<double>::infinity()};
  }
  return std::asin(z);
}

inline Complex CmathAcos(const Complex& z) {
  if (std::isinf(z.real()) && std::isnan(z.imag())) {
    return {std::numeric_limits<double>::quiet_NaN(),
            std::numeric_limits<double>::infinity()};
  }
  return std::acos(z);
}

inline Complex CmathAtan(const Complex& z) {
  if (z.real() == 0.0 && (z.imag() == 1.0 || z.imag() == -1.0)) {
    DomainError();
  }
  if (std::isinf(z.real()) && std::isnan(z.imag())) {
    return {std::copysign(std::atan(std::fabs(z.real())), z.real()), -0.0};
  }
  return std::atan(z);
}

inline Complex CmathAcosh(const Complex& z) {
  if (z.real() == 0.0 && std::isnan(z.imag())) {
    const double nan = std::numeric_limits<double>::quiet_NaN();
    return {nan, nan};
  }
  return std::acosh(z);
}

inline Complex CmathAtanh(const Complex& z) {
  if (z == Complex(1.0, 0.0) || z == Complex(-1.0, 0.0)) DomainError();
  return std::atanh(z);
}

// log(z) as (log(|z|), arg(z)), as in CPython; for z == 0 this is
// (-inf, arg(z)), which the two-argument log relies on.
inline Complex CmathLogHelper(const Complex& z) {
  return {std::log(std::abs(z)), std::arg(z)};
}

// Complex division as in CPython (Smith's algorithm); the products of
// infinities and zeros give the same NaN and signed-infinity components
// as CPython's, e.g. log(0, 10) is (-inf + nanj).
inline Complex CmathQuot(const Complex& a, const Complex& b) {
  if (std::fabs(b.imag()) > std::fabs(b.real())) {
    if (b.imag() == 0.0) {
      Fatal("ZeroDivisionError", "complex division by zero");
    }
    const double y = b.real() / b.imag();
    const double denom = b.imag() * (1.0 + y * y);
    return {(a.real() * y + a.imag()) / denom,
            (a.imag() * y - a.real()) / denom};
  }
  if (b.real() == 0.0) {
    Fatal("ZeroDivisionError", "complex division by zero");
  }
  const double y = b.imag() / b.real();
  const double denom = b.real() * (1.0 + y * y);
  return {(a.real() + a.imag() * y) / denom, (a.imag() - a.real() * y) / denom};
}

inline Complex CmathLog(const Complex& z) {
  if (z.real() == 0.0 && z.imag() == 0.0) DomainError();
  return CmathLogHelper(z);
}

inline Complex CmathLog(const Complex& z, const Complex& base) {
  if ((base.real() == 0.0 && base.imag() == 0.0) ||
      (base.real() == 1.0 && base.imag() == 0.0)) {
    DomainError();
  }
  return CmathQuot(CmathLogHelper(z), CmathLogHelper(base));
}

inline Complex CmathLog10(const Complex& z) {
  if (z.real() == 0.0 && z.imag() == 0.0) DomainError();
  return std::log10(z);
}

inline std::tuple<double, double> CmathPolar(const Complex& z) {
  return {std::abs(z), std::arg(z)};
}

inline Complex CmathRect(double r, double phi) {
  const double nan = std::numeric_limits<double>::quiet_NaN();
  if (std::isinf(phi)) {
    if (r == 0.0) return {0.0, 0.0};
    if (std::isnan(r)) return {nan, nan};
    DomainError();
  }
  if (std::isnan(phi)) {
    if (r == 0.0) return {0.0, 0.0};
    if (std::isinf(r)) {
      return {std::numeric_limits<double>::infinity(), nan};
    }
    return {nan, nan};
  }
  if (phi == 0.0 && std::isnan(r)) return {nan, 0.0};
  return std::polar(r, phi);
}

inline bool CmathIsFinite(const Complex& z) {
  return std::isfinite(z.real()) && std::isfinite(z.imag());
}

inline bool CmathIsInf(const Complex& z) {
  return std::isinf(z.real()) || std::isinf(z.imag());
}

inline bool CmathIsNan(const Complex& z) {
  return std::isnan(z.real()) || std::isnan(z.imag());
}

inline bool CmathIsClose(const Complex& a, const Complex& b, double rel_tol,
                         double abs_tol) {
  if (rel_tol < 0.0 || abs_tol < 0.0) {
    Fatal("ValueError", "tolerances must be non-negative");
  }
  if (a == b) return true;
  const double diff = std::abs(a - b);
  return diff <=
         std::max(rel_tol * std::max(std::abs(a), std::abs(b)), abs_tol);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_CMATH_H_
