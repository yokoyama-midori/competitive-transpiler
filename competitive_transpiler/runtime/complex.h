// ---------------------------------------------------------------------------
// complex: construction from numbers or a string, arithmetic, magnitude and
// equality for mixed int / bool / float / complex operands. A complex value
// is Complex (std::complex<double>, defined in prelude.h); integers convert
// through double like float(int), so an integer too large for a double raises
// OverflowError (with --bigint, via Int::ToDouble()).
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_H_
#include <cctype>
#include <cstring>
#include "prelude.h"
#include "containers.h"
#include "int_arith.h"
#include "conversion.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

// ---------------------------------------------------------------------------
// Parsing a complex literal: [sign] number [[sign] [number] j], where a
// number is a float component (digits with single underscores between them,
// a fraction, an exponent) or inf/infinity/nan. Whitespace is allowed only
// at the ends. A misplaced underscore gets CPython's other message.

inline bool ComplexIsDigit(char c) { return c >= '0' && c <= '9'; }

inline bool ComplexWordAt(const Str& s, size_t pos, const char* word) {
  const size_t n = std::strlen(word);
  if (pos + n > s.size()) return false;
  for (size_t i = 0; i < n; ++i) {
    if (std::tolower(static_cast<unsigned char>(s[pos + i])) != word[i])
      return false;
  }
  return true;
}

// Parses one unsigned float component at s[*pos]; on success advances *pos
// past it and sets *value. Underscores have already been validated.
inline bool ParseComplexPart(const Str& s, size_t* pos, double* value) {
  size_t i = *pos;
  if (i < s.size() &&
      (s[i] == 'i' || s[i] == 'I' || s[i] == 'n' || s[i] == 'N')) {
    if (ComplexWordAt(s, i, "infinity")) {
      *value = HUGE_VAL;
      *pos = i + 8;
      return true;
    }
    if (ComplexWordAt(s, i, "inf")) {
      *value = HUGE_VAL;
      *pos = i + 3;
      return true;
    }
    if (ComplexWordAt(s, i, "nan")) {
      *value = std::nan("");
      *pos = i + 3;
      return true;
    }
    return false;
  }
  Str clean;
  const bool has_int = ReadDigits(s, &i, &clean);
  bool has_frac = false;
  if (i < s.size() && s[i] == '.') {
    clean.push_back('.');
    ++i;
    has_frac = ReadDigits(s, &i, &clean);
  }
  if (!has_int && !has_frac) return false;
  if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
    clean.push_back('e');
    ++i;
    if (i < s.size() && (s[i] == '+' || s[i] == '-')) clean.push_back(s[i++]);
    if (!ReadDigits(s, &i, &clean)) return false;
  }
  *value = std::strtod(clean.c_str(), nullptr);
  *pos = i;
  return true;
}

inline Complex ParseComplexString(const Str& original) {
  auto malformed = []() -> Complex {
    Fatal("ValueError", "complex() arg is a malformed string");
  };
  for (size_t i = 0; i < original.size(); ++i) {
    if (original[i] == '_' &&
        !(i > 0 && ComplexIsDigit(original[i - 1]) && i + 1 < original.size() &&
          ComplexIsDigit(original[i + 1]))) {
      Fatal("ValueError",
            "could not convert string to complex: " + Repr(original));
    }
  }
  Str s = Strip(original);
  // One pair of surrounding parentheses is allowed, with whitespace just
  // inside them.
  if (s.size() >= 2 && s.front() == '(' && s.back() == ')')
    s = Strip(s.substr(1, s.size() - 2));
  if (s.empty()) return malformed();
  size_t i = 0;
  bool neg = false;
  if (s[i] == '+' || s[i] == '-') {
    neg = s[i] == '-';
    ++i;
  }
  double first = 0.0;
  const bool has_first = ParseComplexPart(s, &i, &first);
  if (i == s.size()) {
    if (!has_first) return malformed();
    return Complex(neg ? -first : first, 0.0);
  }
  if (!has_first) {
    // [sign]j: a unit imaginary part.
    if ((s[i] == 'j' || s[i] == 'J') && i + 1 == s.size())
      return Complex(0.0, neg ? -1.0 : 1.0);
    return malformed();
  }
  if (s[i] == 'j' || s[i] == 'J') {
    if (i + 1 != s.size()) return malformed();
    return Complex(0.0, neg ? -first : first);
  }
  if (s[i] != '+' && s[i] != '-') return malformed();
  const bool imag_neg = s[i] == '-';
  ++i;
  double imag = 1.0;
  ParseComplexPart(s, &i, &imag);  // an omitted magnitude means 1
  if (i >= s.size() || (s[i] != 'j' && s[i] != 'J') || i + 1 != s.size())
    return malformed();
  return Complex(neg ? -first : first, imag_neg ? -imag : imag);
}

// ---------------------------------------------------------------------------
// Conversion to Complex.

template <typename T>
inline Complex ToComplex(const T& x) {
  using D = std::decay_t<T>;
  if constexpr (std::is_same_v<D, Complex>) {
    return x;
  } else if constexpr (std::is_same_v<D, Str>) {
    return ParseComplexString(x);
  } else if constexpr (std::is_same_v<D, Bool8>) {
    return Complex(static_cast<bool>(x) ? 1.0 : 0.0, 0.0);
  } else if constexpr (std::is_floating_point_v<D> || std::is_integral_v<D>) {
    return Complex(static_cast<double>(x), 0.0);
  }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  else if constexpr (std::is_same_v<D, Int>) {
    return Complex(x.ToDouble(), 0.0);
  } else if constexpr (std::is_same_v<D, Idx>) {
    return Complex(static_cast<double>(static_cast<int64_t>(x)), 0.0);
  }
#endif
  else {
    static_assert(std::is_same_v<D, void>,
                  "ToComplex: unsupported operand type");
  }
}

inline Complex ComplexMulValues(const Complex& x, const Complex& y) {
  return Complex(x.real() * y.real() - x.imag() * y.imag(),
                 x.real() * y.imag() + x.imag() * y.real());
}

// Smith's algorithm: scale by the larger denominator component so that
// neither the quotient nor the denominator overflows for finite inputs.
inline Complex ComplexDivValues(const Complex& x, const Complex& y) {
  const double a = x.real(), b = x.imag(), c = y.real(), d = y.imag();
  double real = 0.0, imag = 0.0;
  if (std::fabs(c) >= std::fabs(d)) {
    const double t = d / c;
    const double denom = c + d * t;
    real = (a + b * t) / denom;
    imag = (b - a * t) / denom;
  } else {
    const double t = c / d;
    const double denom = c * t + d;
    real = (a * t + b) / denom;
    imag = (b * t - a) / denom;
  }
  return Complex(real, imag);
}

// ---------------------------------------------------------------------------
// complex(...) construction.

inline Complex MakeComplex() { return Complex(0.0, 0.0); }

template <typename T>
inline Complex MakeComplex(const T& x) {
  return ToComplex(x);
}

template <typename A, typename B>
inline Complex MakeComplex(const A& real, const B& imag) {
  using R = std::decay_t<A>;
  using I = std::decay_t<B>;
  if constexpr (std::is_same_v<R, Str>) {
    Fatal("TypeError", "complex() can't take second arg if first is a string");
  } else if constexpr (std::is_same_v<I, Str>) {
    Fatal("TypeError", "complex() second arg can't be a string");
  } else {
    // r + w*j by components (multiplying by j would turn an infinite part
    // into a NaN through inf*0).
    const Complex r = ToComplex(real), w = ToComplex(imag);
    const double re =
        std::is_same_v<I, Complex> ? r.real() - w.imag() : r.real();
    const double im =
        std::is_same_v<R, Complex> ? w.real() + r.imag() : w.real();
    return Complex(re, im);
  }
}

// ---------------------------------------------------------------------------
// Arithmetic.

// Binary exponentiation with an overflow check for finite results: CPython
// raises OverflowError when the magnitude is beyond the double range.
inline Complex ComplexPowInt(Complex base, uint64_t exp, bool check_overflow) {
  auto checked = [&](const Complex& v) {
    if (check_overflow &&
        (!std::isfinite(v.real()) || !std::isfinite(v.imag())))
      Fatal("OverflowError", "complex exponentiation");
    return v;
  };
  Complex result(1.0, 0.0);
  while (exp > 0) {
    if (exp & 1) result = checked(ComplexMulValues(result, base));
    exp >>= 1;
    if (exp > 0) base = checked(ComplexMulValues(base, base));
  }
  return result;
}

template <typename A, typename B>
inline Complex ComplexAdd(const A& a, const B& b) {
  const Complex x = ToComplex(a), y = ToComplex(b);
  return Complex(x.real() + y.real(), x.imag() + y.imag());
}

template <typename A, typename B>
inline Complex ComplexSub(const A& a, const B& b) {
  const Complex x = ToComplex(a), y = ToComplex(b);
  return Complex(x.real() - y.real(), x.imag() - y.imag());
}

template <typename A, typename B>
inline Complex ComplexMul(const A& a, const B& b) {
  return ComplexMulValues(ToComplex(a), ToComplex(b));
}

template <typename A, typename B>
inline Complex ComplexDiv(const A& a, const B& b) {
  const Complex x = ToComplex(a), y = ToComplex(b);
  if (y.real() == 0.0 && y.imag() == 0.0)
    Fatal("ZeroDivisionError", "complex division by zero");
  return ComplexDivValues(x, y);
}

template <typename A, typename B>
inline Complex ComplexPow(const A& a, const B& b) {
  const Complex base = ToComplex(a), exp = ToComplex(b);
  const double er = exp.real(), ei = exp.imag();
  if (er == 0.0 && ei == 0.0) return Complex(1.0, 0.0);
  if (base.real() == 0.0 && base.imag() == 0.0) {
    if (ei == 0.0 && !(er < 0.0)) return Complex(0.0, 0.0);
    Fatal("ZeroDivisionError", "0.0 to a negative or complex power");
  }
  const bool finite = std::isfinite(base.real()) &&
                      std::isfinite(base.imag()) && std::isfinite(er) &&
                      std::isfinite(ei);
  const double r = std::hypot(base.real(), base.imag());
  const bool finite_r = finite && std::isfinite(r);
  // A small integer-valued real exponent (|e| <= 100, as in CPython):
  // binary exponentiation, which is exact where the polar formula below
  // would lose the last digits.
  const bool integral = finite && ei == 0.0 && std::floor(er) == er;
  if (integral && std::fabs(er) <= 100.0) {
    const int64_t e = static_cast<int64_t>(er);
    if (e >= 0) return ComplexPowInt(base, static_cast<uint64_t>(e), finite_r);
    const Complex p = ComplexPowInt(base, static_cast<uint64_t>(-e), false);
    if (p.real() == 0.0 && p.imag() == 0.0)
      Fatal("ZeroDivisionError", "0.0 to a negative or complex power");
    if (finite_r && (!std::isfinite(p.real()) || !std::isfinite(p.imag())))
      return Complex(0.0, 0.0);
    return ComplexDivValues(Complex(1.0, 0.0), p);
  }
  // CPython's polar formula: exp((a + ib) * (log r + i*theta)) written with
  // pow(r, a) * exp(-b*theta) for the magnitude.
  const double theta = std::atan2(base.imag(), base.real());
  // Large integer powers can accumulate rounding error in MinGW's double
  // pow. Use the wider standard overload for the radial power in that case.
  const double radius =
      integral ? static_cast<double>(std::pow(static_cast<long double>(r), er))
               : std::pow(r, er);
  const double res_r = radius * std::exp(-ei * theta);
  if (finite_r && std::isinf(res_r))
    Fatal("OverflowError", "complex exponentiation");
  const double res_theta = er * theta + ei * std::log(r);
  return Complex(res_r * std::cos(res_theta), res_r * std::sin(res_theta));
}

// Equality with an integer operand is exact (2**60 + 1 is not complex(2**60),
// and a huge Int with --bigint may exceed the double range): ComplexKey (in
// int_arith.h) converts the complex operand to the integer type exactly, or
// reports that no such integer exists. Other types compare componentwise.
template <typename A, typename B>
inline bool ComplexEq(const A& a, const B& b) {
  using D = std::decay_t<A>;
  using E = std::decay_t<B>;
  if constexpr (std::is_same_v<D, Complex> && std::is_same_v<E, Complex>) {
    return a == b;
  } else if constexpr (std::is_same_v<D, Complex> && std::is_same_v<E, Bool8>) {
    int64_t key = 0;
    return ComplexKey(a, key) &&
           key == (static_cast<bool>(b) ? int64_t{1} : int64_t{0});
  } else if constexpr (std::is_same_v<E, Complex> && std::is_same_v<D, Bool8>) {
    int64_t key = 0;
    return ComplexKey(b, key) &&
           key == (static_cast<bool>(a) ? int64_t{1} : int64_t{0});
  } else if constexpr (std::is_same_v<D, Complex> && IsInt<E>) {
    E key;
    return ComplexKey(a, key) && key == b;
  } else if constexpr (std::is_same_v<E, Complex> && IsInt<D>) {
    D key;
    return ComplexKey(b, key) && key == a;
  } else if constexpr (std::is_same_v<D, Complex> && !std::is_same_v<E, Str>) {
    if (a.imag() != 0.0) return false;
    return a == ToComplex(b);
  } else if constexpr (std::is_same_v<E, Complex> && !std::is_same_v<D, Str>) {
    if (b.imag() != 0.0) return false;
    return ToComplex(a) == b;
  } else {
    return ToComplex(a) == ToComplex(b);
  }
}

template <typename T>
inline double ComplexAbs(const T& z) {
  return std::abs(ToComplex(z));
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_COMPLEX_H_
