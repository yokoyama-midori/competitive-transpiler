// ---------------------------------------------------------------------------
// complex string conversion
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_REPR_COMPLEX_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_REPR_COMPLEX_H_
#include "prelude.h"
#include "to_str.h"
#include "float_str.h"

namespace rt {

// One part of a complex value in repr/str form: FloatRepr of the absolute
// value with a trailing ".0" removed ("1.0" -> "1", "-0.0" -> "0" with
// negative set). NaN is never negative.
inline std::string ComplexPartRepr(double value, bool& negative) {
  negative = std::signbit(value) && !std::isnan(value);
  std::string body = FloatRepr(std::fabs(value));
  if (body.size() >= 2 && body.compare(body.size() - 2, 2, ".0") == 0) {
    body.erase(body.size() - 2);
  }
  return body;
}

// str(complex) and repr(complex) are identical. The real part is omitted
// when it is +0.0; otherwise the value is parenthesized.
inline std::string ComplexString(const Complex& value) {
  bool real_negative = false;
  bool imag_negative = false;
  const std::string real_body = ComplexPartRepr(value.real(), real_negative);
  const std::string imag_body = ComplexPartRepr(value.imag(), imag_negative);
  if (value.real() == 0.0 && !std::signbit(value.real())) {
    return std::string(imag_negative ? "-" : "") + imag_body + "j";
  }
  return "(" + std::string(real_negative ? "-" : "") + real_body +
         (imag_negative ? "-" : "+") + imag_body + "j)";
}

inline std::string ToStr(const Complex& value) { return ComplexString(value); }
inline std::string Repr(const Complex& value) { return ComplexString(value); }
inline const char* FactoryName(const Complex*) { return "complex"; }

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_REPR_COMPLEX_H_
