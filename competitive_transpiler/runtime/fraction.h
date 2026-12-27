// ---------------------------------------------------------------------------
// fractions.Fraction: an exact rational number, kept in lowest terms with a
// positive denominator. The numerator and the denominator are 64 bits (Python's
// are unlimited): a result that does not fit raises OverflowError like the
// integer arithmetic does. Intermediate products use 128 bits.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_FRACTION_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_FRACTION_H_
#include "prelude.h"
#include "conversion.h"
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

using Int128 = __int128;

inline std::string Int128Str(Int128 v) {
  if (v == 0) return "0";
  const bool negative = v < 0;
  unsigned __int128 u = negative ? static_cast<unsigned __int128>(0) -
                                       static_cast<unsigned __int128>(v)
                                 : static_cast<unsigned __int128>(v);
  std::string s;
  while (u > 0) {
    s.push_back(static_cast<char>('0' + static_cast<int>(u % 10)));
    u /= 10;
  }
  if (negative) s.push_back('-');
  return std::string(s.rbegin(), s.rend());
}

inline Int128 Gcd128(Int128 a, Int128 b) {
  if (a < 0) a = -a;
  if (b < 0) b = -b;
  while (b != 0) {
    const Int128 t = a % b;
    a = b;
    b = t;
  }
  return a;
}

struct Fraction {
  int64_t num = 0;
  int64_t den = 1;
  Fraction() = default;
  template <typename T, typename = std::enable_if_t<std::is_integral_v<T> &&
                                                    !std::is_same_v<T, bool>>>
  Fraction(T n)
      : num(static_cast<int64_t>(n)),
        den(1) {}                               // NOLINT: an int is a Fraction.
  Fraction(bool b) : num(b ? 1 : 0), den(1) {}  // NOLINT
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  Fraction(const Int& n)
      : num(IdxOf(n)),
        den(1) {}  // NOLINT: integers beyond 64 bits raise OverflowError
#endif
  Fraction(Idx n, Idx d, int) : num(n), den(d) {}  // already in lowest terms
  explicit operator double() const;
  Fraction& operator+=(const Fraction& other);
};

// n / d in lowest terms; a zero denominator is a ZeroDivisionError naming the
// pair, like CPython's.
inline Fraction FracMake(Int128 n, Int128 d) {
  if (d == 0) Fatal("ZeroDivisionError", "Fraction(" + Int128Str(n) + ", 0)");
  if (d < 0) {
    n = -n;
    d = -d;
  }
  const Int128 g = Gcd128(n, d);
  if (g > 1) {
    n /= g;
    d /= g;
  }
  const Int128 kMax = static_cast<Int128>(INT64_MAX),
               kMin = static_cast<Int128>(INT64_MIN);
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  if (n > kMax || n < kMin || d > kMax) IntOverflow();
#endif
  return Fraction(static_cast<int64_t>(n), static_cast<int64_t>(d), 0);
}

inline double FracToDouble(const Fraction& f) {
  if (f.den == 1) return static_cast<double>(f.num);
  return static_cast<double>(static_cast<long double>(f.num) /
                             static_cast<long double>(f.den));
}
inline Fraction::operator double() const { return FracToDouble(*this); }

template <typename T>
inline constexpr bool IsFracOperand =
    std::is_same_v<T, Fraction> || std::is_integral_v<T> ||
    std::is_same_v<T, Int> || std::is_floating_point_v<T>;
template <typename A, typename B>
using IfFrac = std::enable_if_t<(std::is_same_v<A, Fraction> ||
                                 std::is_same_v<B, Fraction>) &&
                                    IsFracOperand<A> && IsFracOperand<B>,
                                int>;
template <typename T>
inline constexpr bool IsFloating = std::is_floating_point_v<T>;

template <typename T>
inline Fraction ToFrac(const T& x) {
  if constexpr (std::is_same_v<T, Fraction>) {
    return x;
  } else {
    return Fraction(static_cast<int64_t>(x));
  }
}
template <typename T>
inline double FracDouble(const T& x) {
  if constexpr (std::is_same_v<T, Fraction>) {
    return FracToDouble(x);
  } else {
    return static_cast<double>(x);
  }
}

template <typename A, typename B, IfFrac<A, B> = 0>
auto operator+(const A& a, const B& b) {
  if constexpr (IsFloating<A> || IsFloating<B>) {
    return FracDouble(a) + FracDouble(b);
  } else {
    const Fraction x = ToFrac(a), y = ToFrac(b);
    return FracMake(
        static_cast<Int128>(x.num) * y.den + static_cast<Int128>(y.num) * x.den,
        static_cast<Int128>(x.den) * y.den);
  }
}
template <typename A, typename B, IfFrac<A, B> = 0>
auto operator-(const A& a, const B& b) {
  if constexpr (IsFloating<A> || IsFloating<B>) {
    return FracDouble(a) - FracDouble(b);
  } else {
    const Fraction x = ToFrac(a), y = ToFrac(b);
    return FracMake(
        static_cast<Int128>(x.num) * y.den - static_cast<Int128>(y.num) * x.den,
        static_cast<Int128>(x.den) * y.den);
  }
}
template <typename A, typename B, IfFrac<A, B> = 0>
auto operator*(const A& a, const B& b) {
  if constexpr (IsFloating<A> || IsFloating<B>) {
    return FracDouble(a) * FracDouble(b);
  } else {
    const Fraction x = ToFrac(a), y = ToFrac(b);
    return FracMake(static_cast<Int128>(x.num) * y.num,
                    static_cast<Int128>(x.den) * y.den);
  }
}
template <typename A, typename B, IfFrac<A, B> = 0>
auto operator/(const A& a, const B& b) {
  if constexpr (IsFloating<A> || IsFloating<B>) {
    return FloatDiv(FracDouble(a), FracDouble(b));
  } else {
    const Fraction x = ToFrac(a), y = ToFrac(b);
    return FracMake(static_cast<Int128>(x.num) * y.den,
                    static_cast<Int128>(x.den) * y.num);
  }
}
inline Fraction& Fraction::operator+=(const Fraction& other) {
  *this = *this + other;
  return *this;
}
inline Fraction operator-(const Fraction& a) {
  return FracMake(-static_cast<Int128>(a.num), a.den);
}
inline Fraction operator+(const Fraction& a) { return a; }

// -1, 0, 1 (2: unordered, for a NaN).
template <typename A, typename B>
int FracCompare(const A& a, const B& b) {
  if constexpr (IsFloating<A> || IsFloating<B>) {
    const long double x = static_cast<long double>(FracDouble(a)),
                      y = static_cast<long double>(FracDouble(b));
    if (std::isnan(x) || std::isnan(y)) return 2;
    return x < y ? -1 : (x > y ? 1 : 0);
  } else {
    const Fraction x = ToFrac(a), y = ToFrac(b);
    const Int128 l = static_cast<Int128>(x.num) * y.den,
                 r = static_cast<Int128>(y.num) * x.den;
    return l < r ? -1 : (l > r ? 1 : 0);
  }
}
template <typename A, typename B, IfFrac<A, B> = 0>
bool operator==(const A& a, const B& b) {
  return FracCompare(a, b) == 0;
}
template <typename A, typename B, IfFrac<A, B> = 0>
bool operator!=(const A& a, const B& b) {
  return FracCompare(a, b) != 0;
}
template <typename A, typename B, IfFrac<A, B> = 0>
bool operator<(const A& a, const B& b) {
  return FracCompare(a, b) == -1;
}
template <typename A, typename B, IfFrac<A, B> = 0>
bool operator>(const A& a, const B& b) {
  return FracCompare(a, b) == 1;
}
template <typename A, typename B, IfFrac<A, B> = 0>
bool operator<=(const A& a, const B& b) {
  const int c = FracCompare(a, b);
  return c == -1 || c == 0;
}
template <typename A, typename B, IfFrac<A, B> = 0>
bool operator>=(const A& a, const B& b) {
  const int c = FracCompare(a, b);
  return c == 1 || c == 0;
}

template <typename T,
          std::enable_if_t<IsNum<T> || std::is_same_v<T, Bool8>, int> = 0>
bool UnionCrossEq(const Fraction& a, const T& b) {
  if constexpr (std::is_floating_point_v<T>) {
    if (!std::isfinite(b)) return false;
    if (b == 0) return a.num == 0;
    int exponent = 0;
    const double mantissa =
        std::frexp(std::abs(static_cast<double>(b)), &exponent);
    uint64_t numerator = static_cast<uint64_t>(std::ldexp(mantissa, 53));
    exponent -= 53;
    while ((numerator & 1) == 0) {
      numerator >>= 1;
      ++exponent;
    }
    if (exponent >= 0) {
      if (exponent > 63 || numerator > (uint64_t(1) << 63) >> exponent)
        return false;
      const __int128 value = static_cast<__int128>(numerator) << exponent;
      return a.den == 1 &&
             static_cast<__int128>(a.num) == (b < 0 ? -value : value);
    }
    if (exponent < -62) return false;
    const int64_t denominator = int64_t(1) << -exponent;
    const int64_t signed_num = b < 0 ? -static_cast<int64_t>(numerator)
                                     : static_cast<int64_t>(numerator);
    return a.num == signed_num && a.den == denominator;
  } else if constexpr (std::is_same_v<T, Bool8>) {
    return a.den == 1 && a.num == static_cast<bool>(b);
  } else {
    return a.den == 1 && Int(a.num) == b;
  }
}
template <typename T,
          std::enable_if_t<IsNum<T> || std::is_same_v<T, Bool8>, int> = 0>
bool UnionCrossEq(const T& a, const Fraction& b) {
  return UnionCrossEq(b, a);
}

inline int64_t FracFloor(const Fraction& f) { return FloorDiv(f.num, f.den); }
inline int64_t Floor(const Fraction& f) { return FracFloor(f); }
inline int64_t Ceil(const Fraction& f) { return -FloorDiv(-f.num, f.den); }
inline int64_t Trunc(const Fraction& f) { return f.num / f.den; }
inline int64_t FractionToInt(const Fraction& f) { return Trunc(f); }
inline double FractionToFloat(const Fraction& f) { return FracToDouble(f); }
inline int64_t ToInt(const Fraction& f) { return FractionToInt(f); }
inline double ToFloat(const Fraction& f) { return FractionToFloat(f); }
inline Fraction Abs(const Fraction& f) { return f.num < 0 ? -f : f; }
inline bool Truth(const Fraction& f) { return f.num != 0; }

// round(f): to the nearest integer, ties to even.
inline int64_t Round(const Fraction& f) {
  const Int128 n = 2 * static_cast<Int128>(f.num) + f.den,
               d = 2 * static_cast<Int128>(f.den);
  Int128 q = n / d;
  if (n % d != 0 && (n < 0)) --q;       // floor
  if (n % d == 0 && (q % 2 != 0)) --q;  // a tie goes to the even neighbor
  return static_cast<int64_t>(q);
}

// a // b and a % b (a Fraction and an int or Fraction give an int and a
// Fraction; a float gives floats).
template <typename A, typename B, IfFrac<A, B> = 0>
auto FracFloorDiv(const A& a, const B& b) {
  if constexpr (IsFloating<A> || IsFloating<B>) {
    return FloorDiv(FracDouble(a), FracDouble(b));
  } else {
    return FracFloor(a / b);
  }
}
template <typename A, typename B, IfFrac<A, B> = 0>
auto FracMod(const A& a, const B& b) {
  if constexpr (IsFloating<A> || IsFloating<B>) {
    return Mod(FracDouble(a), FracDouble(b));
  } else {
    return a - b * Fraction(FracFloor(a / b));
  }
}

inline Fraction FracIntPow(const Fraction& f, Idx e_) {
  int64_t e = e_;
  if (e < 0) {
    if (f.num == 0) Fatal("ZeroDivisionError", "Fraction(1, 0)");
    return FracIntPow(
        Fraction(f.den * (f.num < 0 ? -1 : 1), f.num < 0 ? -f.num : f.num, 0),
        -e);
  }
  Fraction result(1);
  Fraction base = f;
  while (e > 0) {
    if (e & 1) result = result * base;
    e >>= 1;
    if (e > 0) base = base * base;
  }
  return result;
}
// The typed forms: Fraction ** int is a Fraction, anything with a float is a
// float.
template <typename B>
Fraction FracPowInt(const Fraction& a, const B& b) {
  return FracIntPow(a, static_cast<int64_t>(b));
}

inline std::string ToStr(const Fraction& f) {
  return f.den == 1 ? ToStr(f.num) : ToStr(f.num) + "/" + ToStr(f.den);
}
inline std::string Repr(const Fraction& f) {
  return "Fraction(" + ToStr(f.num) + ", " + ToStr(f.den) + ")";
}

template <>
struct Hasher<Fraction> {
  size_t operator()(const Fraction& f) const {
    return f.den == 1
               ? Hasher<int64_t>()(f.num)
               : Hasher<int64_t>()(f.num) * 31 + Hasher<int64_t>()(f.den);
  }
};

// hash(f): the same value as hash() of an equal int or float, and CPython's
// formula otherwise.
inline int64_t HashOf(const Fraction& f) {
  constexpr int64_t kModulus = (int64_t{1} << 61) - 1;
  if (f.den == 1) {
    const int64_t v = f.num;
    int64_t h = v < 0 ? -((-(v + 1) + 1) % kModulus) : v % kModulus;
    return h == -1 ? -2 : h;
  }
  Int128 inverse = 1, base = f.den % kModulus;
  for (int64_t e = kModulus - 2; e > 0;
       e >>= 1) {  // den ** (P - 2) mod P: the modular inverse
    if (e & 1) inverse = inverse * base % kModulus;
    base = base * base % kModulus;
  }
  const Int128 magnitude =
      static_cast<Int128>(f.num < 0 ? -static_cast<Int128>(f.num) : f.num);
  int64_t h = static_cast<int64_t>((magnitude % kModulus) * inverse % kModulus);
  if (f.num < 0) h = -h;
  return h == -1 ? -2 : h;
}

// Fraction(...)
inline Fraction FracNew() { return Fraction(); }
inline Fraction FracNew(const Fraction& f) { return f; }
inline Fraction FracNew(Idx n) { return Fraction(n); }
inline Fraction FracNew(bool b) { return Fraction(b); }
inline Fraction FracNew(double x) {
  if (std::isnan(x)) Fatal("ValueError", "cannot convert NaN to integer ratio");
  if (std::isinf(x))
    Fatal("OverflowError", "cannot convert Infinity to integer ratio");
  int exponent = 0;
  double mantissa = std::frexp(
      x, &exponent);  // x = mantissa * 2**exponent, 0.5 <= |mantissa| < 1
  Int128 n = static_cast<Int128>(std::ldexp(mantissa, 53));
  exponent -= 53;
  Int128 d = 1;
  if (exponent >= 0) {
    if (exponent > 62) IntOverflow();
    n <<= exponent;
  } else {
    if (-exponent > 126) IntOverflow();
    d <<= -exponent;
  }
  return FracMake(n, d);
}
inline Fraction FracNew(const Str& original) {
  auto invalid = [&]() -> Fraction {
    Fatal("ValueError", "Invalid literal for Fraction: " + Repr(original));
  };
  const Str s = Strip(original);
  size_t i = 0;
  bool negative = false;
  if (i < s.size() && (s[i] == '+' || s[i] == '-')) {
    negative = s[i] == '-';
    ++i;
  }
  Str whole, fraction, denominator, exponent;
  const bool has_digits = ReadDigits(s, &i, &whole);
  Int128 n = 0, d = 1;
  auto to128 = [&](const Str& digits) {
    Int128 v = 0;
    for (char c : digits) {
      v = v * 10 + (c - '0');
      if (v > (static_cast<Int128>(1) << 100)) IntOverflow();
    }
    return v;
  };
  if (i < s.size() && s[i] == '/' && has_digits) {
    ++i;
    if (!ReadDigits(s, &i, &denominator) || i != s.size()) return invalid();
    n = to128(whole);
    d = to128(denominator);
  } else {
    bool has_fraction = false;
    if (i < s.size() && s[i] == '.') {
      ++i;
      has_fraction = ReadDigits(s, &i, &fraction) || true;
    }
    if (!has_digits && fraction.empty()) return invalid();
    int64_t shift = 0;
    if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
      ++i;
      bool exp_negative = false;
      if (i < s.size() && (s[i] == '+' || s[i] == '-')) {
        exp_negative = s[i] == '-';
        ++i;
      }
      if (!ReadDigits(s, &i, &exponent)) return invalid();
      shift = static_cast<int64_t>(to128(exponent));
      if (exp_negative) shift = -shift;
    }
    if (i != s.size()) return invalid();
    (void)has_fraction;
    n = to128(whole + fraction);
    d = 1;
    shift -= static_cast<int64_t>(fraction.size());
    if (shift > 36 || shift < -36) IntOverflow();
    for (int64_t k = 0; k < (shift < 0 ? -shift : shift); ++k) {
      if (shift > 0) {
        n *= 10;
      } else {
        d *= 10;
      }
    }
  }
  return FracMake(negative ? -n : n, d);
}
template <typename A, typename B>
Fraction FracNew(const A& a, const B& b) {
  return ToFrac(a) / ToFrac(b);
}

// f.limit_denominator(max_denominator): the closest Fraction with a denominator
// at most max_denominator.
inline Fraction LimitDenominator(const Fraction& f,
                                 Idx max_denominator_ = 1000000) {
  const int64_t max_denominator = max_denominator_;
  if (max_denominator < 1)
    Fatal("ValueError", "max_denominator should be at least 1");
  if (f.den <= max_denominator) return f;
  const Int128 denominator = f.den;
  Int128 whole = f.num / denominator;
  Int128 remainder = f.num % denominator;
  if (remainder < 0) {
    --whole;
    remainder += denominator;
  }

  // Bracket the fractional part with Farey neighbors. The next mediant
  // has the smallest possible denominator between the current bounds.
  struct Bound {
    Int128 num, den, gap;
  };
  Bound lower{0, 1, remainder}, upper{1, 1, denominator - remainder};
  while (lower.den + upper.den <= max_denominator) {
    Bound& moving = lower.gap > upper.gap ? lower : upper;
    const Bound& fixed = lower.gap > upper.gap ? upper : lower;
    // Skip consecutive moves in the same direction without crossing the target.
    const Int128 steps = std::min(moving.gap / fixed.gap,
                                  (max_denominator - moving.den) / fixed.den);
    moving.num += steps * fixed.num;
    moving.den += steps * fixed.den;
    moving.gap -= steps * fixed.gap;
  }

  const Int128 left_distance = lower.gap * upper.den;
  const Int128 right_distance = upper.gap * lower.den;
  const bool take_lower =
      left_distance < right_distance ||
      (left_distance == right_distance && lower.den <= upper.den);
  const Bound& nearest = take_lower ? lower : upper;
  return FracMake(whole * nearest.den + nearest.num, nearest.den);
}

inline std::tuple<int64_t, int64_t> AsIntegerRatio(const Fraction& f) {
  return {f.num, f.den};
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// Fraction handles only 64-bit numerators and denominators (an out-of-range Int
// raises OverflowError).
inline Fraction FracNew(const Int& n) { return Fraction(IdxOf(n)); }
#endif

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_FRACTION_H_
