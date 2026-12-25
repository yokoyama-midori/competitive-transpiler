// ---------------------------------------------------------------------------
// format(complex, spec) for std::complex<double> (Complex in prelude.h)
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_FORMAT_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_FORMAT_H_
#include "prelude.h"
#include "format.h"
#include "to_str.h"

namespace rt {

// Formats one part (real or imaginary) without its sign: `negative` reports
// the effective sign after the z flag drops the sign of a rounded -0. With
// no presentation type and no precision, the part is the repr form with a
// trailing ".0" removed; the alternate form then ensures a decimal point.
// With no type but a precision, the part uses 'g' (unlike float, which
// keeps a ".0" and switches to exponential notation one digit earlier).
inline Str FormatComplexPart(double value, const FormatSpec& f,
                             bool& negative) {
  FormatSpec part = f;
  part.sign = '-';
  part.width = 0;
  part.grouping = 0;
  part.zero = false;
  part.align = 0;
  part.fill = ' ';
  const bool no_type = f.type == 0;
  if (no_type && f.precision >= 0) part.type = 'g';
  if (no_type && f.precision < 0) part.alt = false;  // handled below
  const Str signed_body = FormatDouble(value, part);
  negative = !signed_body.empty() && signed_body[0] == '-';
  Str body = negative ? signed_body.substr(1) : signed_body;
  if (no_type && f.precision < 0) {
    if (body.size() >= 2 && body.compare(body.size() - 2, 2, ".0") == 0) {
      body.erase(body.size() - 2);
    }
    if (f.alt && body != "inf" && body != "nan" &&
        body.find('.') == Str::npos) {
      const size_t epos = body.find('e');
      if (epos != Str::npos) {
        body.insert(epos, 1, '.');
      } else {
        body += '.';
      }
    }
  }
  if (f.grouping != 0) body = GroupDigits(body, f.grouping);
  return body;
}

inline Str FormatComplex(const Complex& value, const FormatSpec& f) {
  switch (f.type) {
    case 0:
    case 'e':
    case 'E':
    case 'f':
    case 'F':
    case 'g':
    case 'G':
    case 'n':
      break;
    default:
      UnknownFormatCode(f.type, "complex");
  }
  if (f.zero || (f.fill_given && f.fill == '0')) {
    BadFormat("Zero padding is not allowed in complex format specifier");
  }
  if (f.align == '=') {
    BadFormat("'=' alignment flag is not allowed in complex format specifier");
  }
  bool real_negative = false;
  bool imag_negative = false;
  const Str real_body = FormatComplexPart(value.real(), f, real_negative);
  const Str imag_body = FormatComplexPart(value.imag(), f, imag_negative);
  Str body;
  if (f.type != 0) {
    body = SignString(f, real_negative) + real_body +
           (imag_negative ? "-" : "+") + imag_body + "j";
  } else if (value.real() == 0.0 && !std::signbit(value.real())) {
    // No type: a +0.0 real part is omitted, and the sign option applies to
    // the imaginary part.
    body = SignString(f, imag_negative) + imag_body + "j";
  } else {
    body = "(" + SignString(f, real_negative) + real_body +
           (imag_negative ? "-" : "+") + imag_body + "j)";
  }
  FormatSpec pad = f;
  pad.grouping = 0;  // grouping already applied to each part
  pad.zero = false;
  return PadFormatted(pad, "", body, '>');
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_FORMAT_H_
