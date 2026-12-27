// ---------------------------------------------------------------------------
// math
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MATH_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MATH_H_
#include <array>
#include <cstring>
#include "prelude.h"
#include "exceptions.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

inline double Sqrt(double x) {
  if (x < 0) DomainError();
  return std::sqrt(x);
}

inline double Log(double x) {
  if (x <= 0) DomainError();
  return std::log(x);
}

inline double Log(double x, double base) {
  if (base <= 0) DomainError();
  double denominator = Log(base);
  if (denominator == 0.0) Fatal("ZeroDivisionError", "float division by zero");
  return Log(x) / denominator;
}

inline double Log2(double x) {
  if (x <= 0) DomainError();
  return std::log2(x);
}

inline double Log10(double x) {
  if (x <= 0) DomainError();
  return std::log10(x);
}

inline Int Floor(double x) { return DoubleToInt(std::floor(x)); }
inline Int Ceil(double x) { return DoubleToInt(std::ceil(x)); }
inline Int Trunc(double x) { return DoubleToInt(std::trunc(x)); }

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Int GcdOf(
    const Int& a,
    const Int& b);  // Defined at the end of this file (before Gcd and Lcm
                    // templates so they can find the Int overload).
inline Int LcmOf(const Int& a, const Int& b);
#endif
inline int64_t GcdOf(int64_t a, int64_t b) {
  if (a < 0) a = -a;
  if (b < 0) b = -b;
  while (b != 0) {
    int64_t t = a % b;
    a = b;
    b = t;
  }
  return a;
}

template <typename... Args>
Int Gcd(Args... args) {
  Int result = 0;
  ((result = GcdOf(result, args)), ...);
  return result;
}

inline int64_t LcmOf(int64_t a, int64_t b) {
  if (a == 0 || b == 0) return 0;
  if (a < 0) a = -a;
  if (b < 0) b = -b;
  return a / GcdOf(a, b) * b;
}

template <typename... Args>
Int Lcm(Args... args) {
  Int result = 1;
  ((result = LcmOf(result, args)), ...);
  return result;
}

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
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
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

// pow(base, exp, mod), including a negative exp (modular inverse).
inline int64_t PowMod(int64_t base, int64_t exp, int64_t mod) {
  if (mod == 0) Fatal("ValueError", "pow() 3rd argument cannot be 0");
  const __int128 m = mod < 0 ? -static_cast<__int128>(mod) : mod;
  __int128 b = base % m;
  if (b < 0) b += m;
  if (exp < 0) {
    // Extended Euclid: find b^-1 mod m.
    __int128 r0 = m, r1 = b, t0 = 0, t1 = 1;
    while (r1 != 0) {
      __int128 q = r0 / r1;
      __int128 r2 = r0 - q * r1;
      __int128 t2 = t0 - q * t1;
      r0 = r1;
      r1 = r2;
      t0 = t1;
      t1 = t2;
    }
    if (r0 != 1) {
      Fatal("ValueError", "base is not invertible for the given modulus");
    }
    b = t0 % m;
    if (b < 0) b += m;
    exp = -exp;
  }
  __int128 result = 1 % m;
  while (exp > 0) {
    if (exp & 1) result = result * b % m;
    b = b * b % m;
    exp >>= 1;
  }
  if (mod < 0 && result != 0) result -= m;
  return static_cast<int64_t>(result);
}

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

template <typename T, typename... Args>
inline double MathHypotList(const List<T>& items, Args... args) {
  std::vector<double> vec;
  vec.reserve(static_cast<size_t>(items.size()) + sizeof...(Args));
  double max = 0.0;
  bool nan = false;
  auto add = [&](double value) {
    const double v = std::fabs(value);
    if (std::isnan(v)) nan = true;
    if (v > max) max = v;
    vec.push_back(v);
  };
  for (const auto& item : items.vec()) {
    if constexpr (std::is_same_v<std::decay_t<decltype(item)>, Bool8>) {
      add(static_cast<bool>(item) ? 1.0 : 0.0);
    } else {
      add(static_cast<double>(item));
    }
  }
  (add(static_cast<double>(args)), ...);
  return VectorNorm(vec, max, nan);
}

template <typename T, typename... Args>
inline Int GcdList(const List<T>& items, Args... args) {
  Int result = 0;
  auto convert = [](const auto& item) -> Int {
    if constexpr (std::is_same_v<std::decay_t<decltype(item)>, Bool8>) {
      return Int(static_cast<bool>(item) ? 1 : 0);
    } else {
      return static_cast<Int>(item);
    }
  };
  for (const auto& item : items.vec()) result = GcdOf(result, convert(item));
  ((result = GcdOf(result, args)), ...);
  return result;
}

template <typename T, typename... Args>
inline Int LcmList(const List<T>& items, Args... args) {
  Int result = 1;
  auto convert = [](const auto& item) -> Int {
    if constexpr (std::is_same_v<std::decay_t<decltype(item)>, Bool8>) {
      return Int(static_cast<bool>(item) ? 1 : 0);
    } else {
      return static_cast<Int>(item);
    }
  };
  for (const auto& item : items.vec()) result = LcmOf(result, convert(item));
  ((result = LcmOf(result, args)), ...);
  return result;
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

// math.prod(iterable, *, start=1): int
// products check overflow (IMul). Products mixing float
// are multiplied left to right.
template <typename T, typename S>
auto MathProd(const List<T>& items, S start) {
  if constexpr (std::is_floating_point_v<T> || std::is_floating_point_v<S>) {
    if (items.vec().empty() && !std::is_floating_point_v<S>) {
      Fatal("NotImplementedError",
            "math.prod of an empty float list: the result would be an int in "
            "Python");
    }
    double acc = static_cast<double>(start);
    for (const auto& x : items.vec()) acc *= static_cast<double>(x);
    return acc;
  } else {
    Int acc = static_cast<Int>(start);
    for (const auto& x : items.vec()) acc = IMul(acc, static_cast<Int>(x));
    return acc;
  }
}

// math.modf(x): (fractional part, integer part), both float with the sign of x
inline std::tuple<double, double> MathModf(double x) {
  double ipart;
  const double frac = std::modf(x, &ipart);
  return {frac, ipart};
}

// Each finite binary64 value is an integer multiple of 2^-1074. Accumulate
// those units exactly, then retain 53 bits with a guard and sticky bit.
class FsumUnits {
 public:
  void Reset() { words_ = {}; }

  void Add(double value) {
    uint64_t bits;
    static_assert(
        sizeof(bits) == sizeof(value) && std::numeric_limits<double>::is_iec559,
        "fsum requires binary64");
    std::memcpy(&bits, &value, sizeof(bits));
    const unsigned exponent = (bits >> 52) & 0x7ff;
    const uint64_t fraction = bits & ((uint64_t{1} << 52) - 1);
    const uint64_t significand = fraction | (exponent ? uint64_t{1} << 52 : 0);
    const unsigned shift = exponent ? exponent - 1 : 0;
    const unsigned index = shift / 64;
    const unsigned offset = shift % 64;
    const bool negative = bits >> 63;
    Apply(index, significand << offset, negative);
    if (offset != 0) Apply(index + 1, significand >> (64 - offset), negative);
  }

  double Rounded() const {
    const bool negative = words_.back() >> 63;
    Words magnitude = words_;
    if (negative) {
      uint64_t carry = 1;
      for (uint64_t& word : magnitude) {
        word = ~word + carry;
        carry = carry && word == 0;
      }
    }
    size_t end = magnitude.size();
    while (end != 0 && magnitude[end - 1] == 0) --end;
    if (end == 0) return 0.0;
    const unsigned length = static_cast<unsigned>((end - 1) * 64) + 64 -
                            __builtin_clzll(magnitude[end - 1]);
    const unsigned dropped = length > 53 ? length - 53 : 0;
    const unsigned index = dropped / 64;
    const unsigned offset = dropped % 64;
    uint64_t rounded = magnitude[index] >> offset;
    if (offset != 0) rounded |= magnitude[index + 1] << (64 - offset);
    if (dropped != 0) {
      const unsigned guard = dropped - 1;
      const uint64_t bit = uint64_t{1} << (guard % 64);
      const uint64_t word = magnitude[guard / 64];
      bool sticky = (word & (bit - 1)) != 0;
      for (unsigned i = 0; !sticky && i < guard / 64; ++i)
        sticky = magnitude[i] != 0;
      if ((word & bit) && (sticky || (rounded & 1))) ++rounded;
    }
    const double value = std::ldexp(static_cast<double>(rounded),
                                    static_cast<int>(dropped) - 1074);
    return negative ? -value : value;
  }

 private:
  // 2098 magnitude bits cover DBL_MAX; spare bits cover addition before
  // overflow is checked and the sign in two's complement.
  using Words = std::array<uint64_t, 34>;
  Words words_{};

  void Apply(unsigned index, uint64_t part, bool negative) {
    while (part != 0 && index < words_.size()) {
      const uint64_t before = words_[index];
      const uint64_t after = negative ? before - part : before + part;
      words_[index++] = after;
      part = negative ? after > before : after < before;
    }
  }
};

// An exact prefix can round to DBL_MAX even when combining its two largest
// components overflows before a small opposite-sign component is counted.
// Track that rounding with error-free two-term sums when needed.
inline void CheckFsumTerm(std::vector<double>& components, double carry) {
  size_t kept = 0;
  for (double part : components) {
    const double merged = carry + part;
    if (std::isinf(merged))
      Fatal("OverflowError", "intermediate overflow in fsum");
    const double recovered_part = merged - carry;
    const double error =
        (carry - (merged - recovered_part)) + (part - recovered_part);
    if (error != 0.0) components[kept++] = error;
    carry = merged;
  }
  components.resize(kept);
  if (carry != 0.0) components.push_back(carry);
}

template <typename L>
double MathFsum(const L& items) {
  FsumUnits total;
  bool positive_inf = false, negative_inf = false, nan = false;
  const auto& values = items.vec();
  auto start = values.begin();
  std::optional<std::vector<double>> overflow_terms;
  for (auto it = start; it != values.end(); ++it) {
    const double value = static_cast<double>(*it);
    if (std::isfinite(value)) {
      total.Add(value);
      if (overflow_terms) {
        CheckFsumTerm(*overflow_terms, value);
      } else if (std::abs(total.Rounded()) >=
                 std::numeric_limits<double>::max()) {
        overflow_terms.emplace();
        for (auto previous = start; previous != it + 1; ++previous) {
          CheckFsumTerm(*overflow_terms, static_cast<double>(*previous));
        }
      }
    } else {
      total.Reset();
      start = it + 1;
      overflow_terms.reset();
      if (std::isnan(value))
        nan = true;
      else if (value < 0)
        negative_inf = true;
      else
        positive_inf = true;
    }
  }
  if (positive_inf && negative_inf) Fatal("ValueError", "-inf + inf in fsum");
  if (nan) return std::numeric_limits<double>::quiet_NaN();
  if (positive_inf || negative_inf)
    return std::copysign(std::numeric_limits<double>::infinity(),
                         negative_inf ? -1.0 : 1.0);
  return total.Rounded();
}

// math.erf, math.erfc: when the argument is constant, g++
// must not compute at compile time (with correctly rounded values), so go
// through volatile (CPython computes with libm at runtime, so the last digit
// may differ).
inline double MathErf(double x) {
  volatile double v = x;
  return std::erf(v);
}
inline double MathErfc(double x) {
  volatile double v = x;
  return std::erfc(v);
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// --bigint: arbitrary-precision integers
inline Int GcdOf(const Int& a, const Int& b) { return Int::Gcd(a, b); }
inline Int LcmOf(const Int& a, const Int& b) {
  if (a.IsZero() || b.IsZero()) return Int();
  return rt::Abs(a / Int::Gcd(a, b) * b);
}
inline Int ISqrt(const Int& n) {
  if (n.Sign() < 0) Fatal("ValueError", "isqrt() argument must be nonnegative");
  return Int::Isqrt(n);
}
inline Int Factorial(const Int& n) {
  if (n.Sign() < 0)
    Fatal("ValueError", "factorial() not defined for negative values");
  int64_t m = IdxOf(n);
  Int result = 1;
  for (int64_t i = 2; i <= m; ++i) result = result * Int(i);
  return result;
}
inline Int Comb(const Int& n, const Int& k0) {
  if (n.Sign() < 0) Fatal("ValueError", "n must be a non-negative integer");
  if (k0.Sign() < 0) Fatal("ValueError", "k must be a non-negative integer");
  if (k0 > n) return Int();
  Int k = (n - k0 < k0) ? n - k0 : k0;
  int64_t kk = IdxOf(k);
  Int result = 1;
  for (int64_t i = 1; i <= kk; ++i) result = result * (n - k + Int(i)) / Int(i);
  return result;
}
inline Int Perm(const Int& n, const Int& k0) {
  if (n.Sign() < 0) Fatal("ValueError", "n must be a non-negative integer");
  if (k0.Sign() < 0) Fatal("ValueError", "k must be a non-negative integer");
  if (k0 > n) return Int();
  int64_t kk = IdxOf(k0);
  Int result = 1;
  for (int64_t i = 0; i < kk; ++i) result = result * (n - Int(i));
  return result;
}
inline Int Perm(const Int& n) { return Perm(n, n); }
inline Int PowMod(const Int& base, const Int& exp, const Int& mod) {
  if (mod.IsZero()) Fatal("ValueError", "pow() 3rd argument cannot be 0");
  return Int::PowMod(base, exp, mod);
}
#endif

// float.is_integer(): finite and equal to its truncation (inf/NaN are False).
inline bool FloatIsInteger(double x) {
  return std::isfinite(x) && std::trunc(x) == x;
}

// float.hex(): hexadecimal floating-point string, as in CPython.
inline Str FloatHex(double x) {
  if (std::isnan(x)) return "nan";
  if (std::isinf(x)) return x < 0 ? "-inf" : "inf";
  uint64_t bits = 0;
  std::memcpy(&bits, &x, sizeof(bits));
  const bool neg = (bits >> 63) != 0;
  const int exp = static_cast<int>((bits >> 52) & 0x7ff);
  const uint64_t frac = bits & ((1ULL << 52) - 1);
  const auto hexdigits = [](uint64_t v, int n) {
    const char* digits = "0123456789abcdef";
    Str s;
    for (int i = n - 1; i >= 0; --i) s.push_back(digits[(v >> (4 * i)) & 0xf]);
    return s;
  };
  Str out = neg ? "-0x" : "0x";
  if (exp == 0 && frac == 0) return out + "0.0p+0";
  if (exp == 0) return out + "0." + hexdigits(frac, 13) + "p-1022";
  const int e = exp - 1023;
  out += "1." + hexdigits(frac, 13) + "p";
  out += e >= 0 ? "+" : "-";
  out += std::to_string(e >= 0 ? e : -e);
  return out;
}

// float.as_integer_ratio(): exact (numerator, denominator) in lowest terms.
inline std::tuple<Int, Int> FloatAsIntegerRatio(double x) {
  if (std::isnan(x))
    Fatal("ValueError", "cannot convert float NaN to integer ratio");
  if (std::isinf(x))
    Fatal("OverflowError", "cannot convert float infinity to integer ratio");
  if (x == 0.0) return {Int(0), Int(1)};
  int e = 0;
  const double m = std::frexp(x, &e);
  uint64_t mant = static_cast<uint64_t>(std::ldexp(std::fabs(m), 53));
  int k = e - 53;  // |x| == mant * 2^k
  while ((mant & 1) == 0) {
    mant >>= 1;
    ++k;
  }
  Int num = Int(static_cast<int64_t>(mant));
  Int den = Int(1);
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  if (k >= 0)
    num = IShl(num, Int(k));
  else
    den = IShl(den, Int(-k));
#else
  const auto shift_left = [](int64_t v, int shift) {
    if (shift >= 63 || v > (INT64_MAX >> shift))
      Fatal("OverflowError", "as_integer_ratio result too large for int");
    return static_cast<int64_t>(v << shift);
  };
  if (k >= 0)
    num = Int(shift_left(static_cast<int64_t>(num), k));
  else
    den = Int(shift_left(1, -k));
#endif
  if (x < 0) num = -num;
  return {num, den};
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MATH_H_
