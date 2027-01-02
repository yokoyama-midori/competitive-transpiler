// ---------------------------------------------------------------------------
// decimal.Decimal (finite values only).
// The coefficient is stored as decimal digits without leading zeros; arithmetic
// uses DecBig (base 1e9). DecFix chooses the rounding position from the leading
// digit, context precision, and minimum exponent. Not supported: Infinity and
// NaN, the context flags and traps other than the default ones, and
// localcontext. A condition that the default context traps raises the matching
// exception family (ZeroDivisionError for a division by zero, ArithmeticError
// for the others).
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_DECIMAL_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_DECIMAL_H_
#include <cctype>
#include <functional>
#include <string_view>
#include "prelude.h"
#include "exceptions.h"
#include "format.h"
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

constexpr uint32_t kDecBase = 1000000000u;

struct DecBig {
  std::vector<uint32_t>
      d;  // little endian, base 1e9, no leading zero limbs (empty is 0)
};

inline void DecTrim(DecBig& a) {
  while (!a.d.empty() && a.d.back() == 0) a.d.pop_back();
}

inline DecBig DecFromU64(uint64_t v) {
  DecBig r;
  while (v != 0) {
    r.d.push_back(static_cast<uint32_t>(v % kDecBase));
    v /= kDecBase;
  }
  return r;
}

inline DecBig DecFromDigits(const std::string& s) {
  DecBig r;
  for (int64_t end = static_cast<int64_t>(s.size()); end > 0; end -= 9) {
    const int64_t begin = std::max<int64_t>(0, end - 9);
    uint32_t v = 0;
    for (int64_t i = begin; i < end; ++i)
      v = v * 10 + static_cast<uint32_t>(s[static_cast<size_t>(i)] - '0');
    r.d.push_back(v);
  }
  DecTrim(r);
  return r;
}

inline std::string DecToDigits(const DecBig& a) {
  if (a.d.empty()) return "0";
  std::string s = std::to_string(a.d.back());
  char buf[16];
  for (size_t i = a.d.size() - 1; i-- > 0;) {
    std::snprintf(buf, sizeof buf, "%09u", a.d[i]);
    s += buf;
  }
  return s;
}

inline int DecCmpBig(const DecBig& a, const DecBig& b) {
  if (a.d.size() != b.d.size()) return a.d.size() < b.d.size() ? -1 : 1;
  for (size_t i = a.d.size(); i-- > 0;) {
    if (a.d[i] != b.d[i]) return a.d[i] < b.d[i] ? -1 : 1;
  }
  return 0;
}

inline DecBig DecAddBig(const DecBig& a, const DecBig& b) {
  DecBig r;
  uint32_t carry = 0;
  for (size_t i = 0; i < std::max(a.d.size(), b.d.size()) || carry != 0; ++i) {
    uint64_t s = carry;
    if (i < a.d.size()) s += a.d[i];
    if (i < b.d.size()) s += b.d[i];
    r.d.push_back(static_cast<uint32_t>(s % kDecBase));
    carry = static_cast<uint32_t>(s / kDecBase);
  }
  return r;
}

// a - b, where a >= b.
inline DecBig DecSubBig(const DecBig& a, const DecBig& b) {
  DecBig r;
  int64_t borrow = 0;
  for (size_t i = 0; i < a.d.size(); ++i) {
    int64_t s = static_cast<int64_t>(a.d[i]) - borrow -
                (i < b.d.size() ? static_cast<int64_t>(b.d[i]) : 0);
    if (s < 0) {
      s += kDecBase;
      borrow = 1;
    } else {
      borrow = 0;
    }
    r.d.push_back(static_cast<uint32_t>(s));
  }
  DecTrim(r);
  return r;
}

inline DecBig DecMulBig(const DecBig& a, const DecBig& b) {
  if (a.d.empty() || b.d.empty()) return DecBig();
  std::vector<uint64_t> acc(a.d.size() + b.d.size() + 1, 0);
  for (size_t i = 0; i < a.d.size(); ++i) {
    uint64_t carry = 0;
    for (size_t j = 0; j < b.d.size(); ++j) {
      const uint64_t cur =
          acc[i + j] + static_cast<uint64_t>(a.d[i]) * b.d[j] + carry;
      acc[i + j] = cur % kDecBase;
      carry = cur / kDecBase;
    }
    size_t k = i + b.d.size();
    while (carry != 0) {
      const uint64_t cur = acc[k] + carry;
      acc[k] = cur % kDecBase;
      carry = cur / kDecBase;
      ++k;
    }
  }
  DecBig r;
  r.d.assign(acc.begin(), acc.end());
  for (auto& x : r.d) x = static_cast<uint32_t>(x);
  DecTrim(r);
  return r;
}

inline DecBig DecMulSmall(const DecBig& a, uint32_t m) {
  DecBig r;
  uint64_t carry = 0;
  for (uint32_t limb : a.d) {
    const uint64_t cur = static_cast<uint64_t>(limb) * m + carry;
    r.d.push_back(static_cast<uint32_t>(cur % kDecBase));
    carry = cur / kDecBase;
  }
  while (carry != 0) {
    r.d.push_back(static_cast<uint32_t>(carry % kDecBase));
    carry /= kDecBase;
  }
  DecTrim(r);
  return r;
}

// a /= m in place; returns the remainder.
inline uint32_t DecDivSmall(DecBig& a, uint32_t m) {
  uint64_t rem = 0;
  for (size_t i = a.d.size(); i-- > 0;) {
    const uint64_t cur = rem * kDecBase + a.d[i];
    a.d[i] = static_cast<uint32_t>(cur / m);
    rem = cur % m;
  }
  DecTrim(a);
  return static_cast<uint32_t>(rem);
}

// Knuth's algorithm D in base 1e9: q = a / b, r = a % b (b != 0).
inline void DecDivMod(const DecBig& a, const DecBig& b, DecBig& q, DecBig& r) {
  if (DecCmpBig(a, b) < 0) {
    q = DecBig();
    r = a;
    return;
  }
  if (b.d.size() == 1) {
    q = a;
    const uint32_t rem = DecDivSmall(q, b.d[0]);
    r = DecFromU64(rem);
    return;
  }
  const uint32_t norm = kDecBase / (b.d.back() + 1);
  DecBig A = DecMulSmall(a, norm), B = DecMulSmall(b, norm);
  A.d.resize(a.d.size() + 1, 0);
  const size_t n = B.d.size(), m = A.d.size() - n - 1;
  std::vector<uint32_t> quo(m + 1, 0);
  for (size_t jj = m + 1; jj-- > 0;) {
    const size_t j = jj;
    const uint64_t num =
        static_cast<uint64_t>(A.d[j + n]) * kDecBase + A.d[j + n - 1];
    uint64_t qhat = num / B.d[n - 1], rhat = num % B.d[n - 1];
    while (qhat >= kDecBase ||
           qhat * B.d[n - 2] > rhat * kDecBase + A.d[j + n - 2]) {
      --qhat;
      rhat += B.d[n - 1];
      if (rhat >= kDecBase) break;
    }
    int64_t borrow = 0;
    uint64_t carry = 0;
    for (size_t i = 0; i < n; ++i) {
      const uint64_t p = qhat * B.d[i] + carry;
      carry = p / kDecBase;
      int64_t sub = static_cast<int64_t>(A.d[i + j]) - borrow -
                    static_cast<int64_t>(p % kDecBase);
      if (sub < 0) {
        sub += kDecBase;
        borrow = 1;
      } else {
        borrow = 0;
      }
      A.d[i + j] = static_cast<uint32_t>(sub);
    }
    int64_t sub =
        static_cast<int64_t>(A.d[j + n]) - borrow - static_cast<int64_t>(carry);
    if (sub < 0) {
      sub += kDecBase;
      borrow = 1;
    } else {
      borrow = 0;
    }
    A.d[j + n] = static_cast<uint32_t>(sub);
    if (borrow != 0) {  // qhat was one too large: add B back
      --qhat;
      uint64_t c = 0;
      for (size_t i = 0; i < n; ++i) {
        uint64_t s = static_cast<uint64_t>(A.d[i + j]) + B.d[i] + c;
        if (s >= kDecBase) {
          s -= kDecBase;
          c = 1;
        } else {
          c = 0;
        }
        A.d[i + j] = static_cast<uint32_t>(s);
      }
      A.d[j + n] = static_cast<uint32_t>((A.d[j + n] + c) % kDecBase);
    }
    quo[j] = static_cast<uint32_t>(qhat);
  }
  q.d = quo;
  DecTrim(q);
  A.d.resize(n);
  DecTrim(A);
  DecDivSmall(A, norm);
  r = A;
}

// ---------------------------------------------------------------------------
// Rounding modes (the strings of decimal.ROUND_*) and the default context.

enum DecRounding : int {
  kDecUp,
  kDecDown,
  kDecCeiling,
  kDecFloor,
  kDecHalfUp,
  kDecHalfDown,
  kDecHalfEven,
  kDec05Up
};

inline int DecParseRounding(const std::string& s) {
  static const char* const names[] = {
      "ROUND_UP",      "ROUND_DOWN",      "ROUND_CEILING",   "ROUND_FLOOR",
      "ROUND_HALF_UP", "ROUND_HALF_DOWN", "ROUND_HALF_EVEN", "ROUND_05UP"};
  for (int i = 0; i < 8; ++i) {
    if (s == names[i]) return i;
  }
  Fatal("TypeError",
        "valid values for rounding are:\n  [ROUND_CEILING, ROUND_FLOOR, "
        "ROUND_UP, ROUND_DOWN,\n   ROUND_HALF_UP, "
        "ROUND_HALF_DOWN, ROUND_HALF_EVEN,\n   ROUND_05UP]");
}

struct DecContext {
  int64_t prec = 28;
  int rounding = kDecHalfEven;
  int64_t emax = 999999;
  int64_t emin = -999999;
};
inline DecContext dec_context;

inline void DecSetPrec(int64_t prec) {
  if (prec < 1 || prec > 999999999999999999LL) {
    Fatal("ValueError", "valid range for prec is [1, MAX_PREC]");
  }
  dec_context.prec = prec;
}

inline void DecSetEmax(int64_t emax) {
  if (emax < 0 || emax > 999999999999999999LL) {
    Fatal("ValueError", "valid range for Emax is [0, MAX_EMAX]");
  }
  dec_context.emax = emax;
}

inline void DecSetEmin(int64_t emin) {
  if (emin > 0 || emin < -999999999999999999LL) {
    Fatal("ValueError", "valid range for Emin is [MIN_EMIN, 0]");
  }
  dec_context.emin = emin;
}

inline void DecSetRounding(const std::string& name) {
  dec_context.rounding = DecParseRounding(name);
}

[[noreturn]] inline void DecInvalid(const std::string& what) {
  Fatal("ArithmeticError", "[<class 'decimal.InvalidOperation'>]" +
                               (what.empty() ? std::string() : " " + what));
}

// ---------------------------------------------------------------------------

struct Decimal {
  bool neg = false;
  std::string digits = "0";  // coefficient, no leading zeros ("0" for zero)
  int64_t exp = 0;
  Decimal() = default;
  Decimal(bool n, std::string d, int64_t e)
      : neg(n), digits(std::move(d)), exp(e) {}
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
  Decimal(const Int& v) {  // NOLINT: arbitrary-precision integers are
                           // represented exactly
    neg = v.Sign() < 0;
    digits = rt::Abs(v).ToString();
  }
#endif
  template <typename T, typename = std::enable_if_t<std::is_integral_v<T> &&
                                                    !std::is_same_v<T, bool>>>
  Decimal(T v) {  // NOLINT: an int is a Decimal (exact).
    const int64_t x = static_cast<int64_t>(v);
    neg = x < 0;
    digits = std::to_string(x);
    if (neg) digits.erase(0, 1);
  }
  Decimal(bool b) : digits(b ? "1" : "0") {}  // NOLINT
  explicit operator double() const;
  bool IsZero() const { return digits == "0"; }
  int64_t Adjusted() const {
    return exp + static_cast<int64_t>(digits.size()) - 1;
  }
};

inline bool Truth(const Decimal& d) { return !d.IsZero(); }

inline std::string DecZeros(int64_t n) {
  return n > 0 ? std::string(static_cast<size_t>(n), '0') : std::string();
}

// The digits of s[pos:] are all zero.
inline bool DecAllZeros(const std::string& s, int64_t pos) {
  for (size_t i = static_cast<size_t>(pos); i < s.size(); ++i) {
    if (s[i] != '0') return false;
  }
  return true;
}

// A nonzero discarded part is either below, at, or above half a unit
// in the retained place. Directed modes only need the sign or retained digit.
inline bool DecRoundAway(const Decimal& x, int64_t kept, int mode) {
  char retained = '0';
  int half = -1;
  if (kept >= 0) {
    const char first = x.digits[static_cast<size_t>(kept)];
    const bool tail = !DecAllZeros(x.digits, kept + 1);
    if (first == '0' && !tail) return false;
    if (kept > 0) retained = x.digits[static_cast<size_t>(kept - 1)];
    if (first == '5' && !tail) half = 0;
    if (first > '5' || (first == '5' && tail)) half = 1;
  }
  switch (mode) {
    case kDecDown:
      return false;
    case kDecUp:
      return true;
    case kDecHalfUp:
      return half >= 0;
    case kDecHalfDown:
      return half > 0;
    case kDecHalfEven:
      return half > 0 || (half == 0 && (retained - '0') % 2 != 0);
    case kDecCeiling:
      return !x.neg;
    case kDecFloor:
      return x.neg;
    default:
      return retained == '0' || retained == '5';  // ROUND_05UP
  }
}

inline std::string DecIncrement(const std::string& coeff) {
  DecBig b = DecFromDigits(coeff);
  return DecToDigits(DecAddBig(b, DecFromU64(1)));
}

// Round to the context's precision without using a place smaller than its
// minimum quantum.
inline Decimal DecFix(const Decimal& x, int64_t prec, int mode) {
  const int64_t min_place = dec_context.emin - (prec - 1);
  if (x.IsZero()) {
    return Decimal(x.neg, "0", std::clamp(x.exp, min_place, dec_context.emax));
  }

  const int64_t digits = static_cast<int64_t>(x.digits.size());
  const int64_t leading_place = x.exp + (digits - 1);
  if (leading_place > dec_context.emax)
    Fatal("ArithmeticError", "[<class 'decimal.Overflow'>]");

  int64_t place = std::max({x.exp, min_place, leading_place - (prec - 1)});
  if (place == x.exp) return x;

  const int64_t kept = leading_place - (place - 1);
  std::string coeff =
      kept <= 0 ? "0" : x.digits.substr(0, static_cast<size_t>(kept));
  if (DecRoundAway(x, kept, mode)) {
    coeff = DecIncrement(coeff);
    if (static_cast<int64_t>(coeff.size()) > prec) {
      if (leading_place == dec_context.emax)
        Fatal("ArithmeticError", "[<class 'decimal.Overflow'>]");
      coeff.pop_back();
      ++place;
    }
  }
  return Decimal(x.neg, coeff, place);
}
inline Decimal DecFix(const Decimal& x) {
  return DecFix(x, dec_context.prec, dec_context.rounding);
}

// Represent x in units of 10^exp, rounding if that unit is coarser.
inline Decimal DecRescale(const Decimal& x, int64_t exp, int mode) {
  if (x.IsZero()) return Decimal(x.neg, "0", exp);
  if (x.exp >= exp)
    return Decimal(x.neg, x.digits + DecZeros(x.exp - exp), exp);
  const int64_t kept = static_cast<int64_t>(x.digits.size()) - (exp - x.exp);
  std::string coeff =
      kept <= 0 ? "0" : x.digits.substr(0, static_cast<size_t>(kept));
  if (DecRoundAway(x, kept, mode)) coeff = DecIncrement(coeff);
  return Decimal(x.neg, coeff, exp);
}

// ---- Construction

inline Decimal DecParse(const Str& original) {
  std::string s;
  {
    size_t b = 0, e = original.size();
    while (b < e && std::isspace(static_cast<unsigned char>(original[b]))) ++b;
    while (e > b && std::isspace(static_cast<unsigned char>(original[e - 1])))
      --e;
    for (size_t i = b; i < e; ++i) {
      if (original[i] != '_') s.push_back(original[i]);
    }
  }
  auto invalid = [&]() -> Decimal {
    Fatal("ArithmeticError",
          "[<class 'decimal.InvalidOperation'>, <class "
          "'decimal.ConversionSyntax'>]");
  };
  size_t i = 0;
  bool neg = false;
  if (i < s.size() && (s[i] == '+' || s[i] == '-')) neg = s[i++] == '-';
  std::string ip, fp;
  while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i])))
    ip.push_back(s[i++]);
  if (i < s.size() && s[i] == '.') {
    ++i;
    while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i])))
      fp.push_back(s[i++]);
  }
  if (ip.empty() && fp.empty()) {
    std::string low;
    for (size_t k = i; k < s.size(); ++k)
      low.push_back(
          static_cast<char>(std::tolower(static_cast<unsigned char>(s[k]))));
    if (ip.empty() && fp.empty() &&
        (low == "inf" || low == "infinity" || low == "nan" || low == "snan")) {
      Fatal("NotImplementedError",
            "Decimal: Infinity and NaN are not supported");
    }
    return invalid();
  }
  int64_t e = 0;
  if (i < s.size() && (s[i] == 'e' || s[i] == 'E')) {
    ++i;
    bool eneg = false;
    if (i < s.size() && (s[i] == '+' || s[i] == '-')) eneg = s[i++] == '-';
    if (i >= s.size()) return invalid();
    while (i < s.size() && std::isdigit(static_cast<unsigned char>(s[i]))) {
      if (e < 100000000000000000LL) e = e * 10 + (s[i] - '0');
      ++i;
    }
    if (eneg) e = -e;
  }
  if (i != s.size()) return invalid();
  std::string digits = ip + fp;
  size_t nz = 0;
  while (nz + 1 < digits.size() && digits[nz] == '0') ++nz;
  digits.erase(0, nz);
  return Decimal(neg, digits, e - static_cast<int64_t>(fp.size()));
}

inline Decimal DecFromDouble(double f) {
  if (!std::isfinite(f))
    Fatal("NotImplementedError", "Decimal: Infinity and NaN are not supported");
  const bool neg = std::signbit(f);
  f = std::fabs(f);
  if (f == 0) return Decimal(neg, "0", 0);
  int e = 0;
  const double m = std::frexp(f, &e);
  uint64_t mant = static_cast<uint64_t>(std::ldexp(m, 53));
  e -= 53;
  while ((mant & 1) == 0 && e < 0) {
    mant >>= 1;
    ++e;
  }
  DecBig n = DecFromU64(mant);
  if (e >= 0) {
    while (e > 0) {
      const int k = std::min(e, 29);
      n = DecMulSmall(n, 1u << k);
      e -= k;
    }
    return Decimal(neg, DecToDigits(n), 0);
  }
  int64_t k = -e;
  for (int64_t left = k; left > 0;) {
    const int64_t step = std::min<int64_t>(left, 12);
    uint32_t p = 1;
    for (int64_t i = 0; i < step; ++i) p *= 5;
    n = DecMulSmall(n, p);
    left -= step;
  }
  return Decimal(neg, DecToDigits(n), -k);
}

inline Decimal DecNew() { return Decimal(); }
inline Decimal DecNew(const Decimal& d) { return d; }
inline Decimal DecNew(int64_t v) { return Decimal(v); }
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline Decimal DecNew(const Int& v) { return Decimal(v); }
#endif
inline Decimal DecNew(bool v) { return Decimal(v); }
inline Decimal DecNew(double v) { return DecFromDouble(v); }
inline Decimal DecNew(const Str& s) { return DecParse(s); }

// ---- Arithmetic

inline Decimal DecAdd(const Decimal& a, const Decimal& b) {
  const int64_t preferred = std::min(a.exp, b.exp);
  const bool floor = dec_context.rounding == kDecFloor;
  const bool negative_zero = a.neg == b.neg ? a.neg : floor;
  if (a.IsZero() && b.IsZero())
    return DecFix(Decimal(negative_zero, "0", preferred));

  if (a.IsZero() || b.IsZero()) {
    const Decimal& value = a.IsZero() ? b : a;
    // Pad toward the preferred exponent only as far as precision can retain.
    const int64_t last_digit =
        std::min(value.exp, value.Adjusted() - (dec_context.prec - 1));
    const int64_t place = std::max(preferred, last_digit);
    return DecFix(
        Decimal(value.neg, value.digits + DecZeros(value.exp - place), place));
  }

  const Decimal& coarse = a.exp >= b.exp ? a : b;
  const Decimal& fine = a.exp >= b.exp ? b : a;
  // When the finer operand is wholly below both the coarse coefficient and the
  // rounding guard, its exact digits cannot affect rounding. Retain its sign
  // and nonzero magnitude one place below those boundaries.
  const int64_t sticky_place =
      std::min(coarse.exp, coarse.Adjusted() - dec_context.prec) - 1;
  const bool sticky = fine.Adjusted() < sticky_place;
  const int64_t place = sticky ? sticky_place : fine.exp;
  const DecBig left =
      DecFromDigits(coarse.digits + DecZeros(coarse.exp - place));
  const DecBig right = sticky ? DecFromU64(1) : DecFromDigits(fine.digits);
  if (coarse.neg == fine.neg) {
    return DecFix(
        Decimal(coarse.neg, DecToDigits(DecAddBig(left, right)), place));
  }

  const int comparison = DecCmpBig(left, right);
  if (comparison == 0) return DecFix(Decimal(negative_zero, "0", preferred));
  const bool left_larger = comparison > 0;
  const DecBig magnitude =
      left_larger ? DecSubBig(left, right) : DecSubBig(right, left);
  return DecFix(Decimal(left_larger ? coarse.neg : fine.neg,
                        DecToDigits(magnitude), place));
}

inline Decimal DecApplySign(const Decimal& a, bool negative) {
  const bool signed_zero = dec_context.rounding == kDecFloor;
  return DecFix(
      Decimal(negative && (!a.IsZero() || signed_zero), a.digits, a.exp));
}

inline Decimal DecNeg(const Decimal& a) { return DecApplySign(a, !a.neg); }
inline Decimal DecPos(const Decimal& a) { return DecApplySign(a, a.neg); }
inline Decimal DecAbs(const Decimal& a) { return DecApplySign(a, false); }

inline Decimal DecSub(const Decimal& a, const Decimal& b) {
  Decimal nb = b;
  nb.neg = !b.neg;
  return DecAdd(a, nb);
}

inline Decimal DecMul(const Decimal& a, const Decimal& b) {
  const bool sign = a.neg != b.neg;
  const int64_t exp = a.exp + b.exp;
  if (a.IsZero() || b.IsZero()) return DecFix(Decimal(sign, "0", exp));
  const DecBig p = DecMulBig(DecFromDigits(a.digits), DecFromDigits(b.digits));
  return DecFix(Decimal(sign, DecToDigits(p), exp));
}

inline void DecCheckDivisor(const Decimal& numerator,
                            const Decimal& denominator) {
  if (!denominator.IsZero()) return;
  if (numerator.IsZero()) DecInvalid("[<class 'decimal.DivisionUndefined'>]");
  Fatal("ZeroDivisionError", "[<class 'decimal.DivisionByZero'>]");
}

inline void DecScaledDivMod(const Decimal& a, const Decimal& b, int64_t place,
                            DecBig& q, DecBig& r) {
  const int64_t shift = a.exp - b.exp - place;
  const DecBig numerator = DecFromDigits(a.digits + DecZeros(shift));
  const DecBig denominator = DecFromDigits(b.digits + DecZeros(-shift));
  DecDivMod(numerator, denominator, q, r);
}

// Compare significands as though each started just before the decimal point.
inline int DecSignificandOrder(const Decimal& a, const Decimal& b) {
  const size_t count = std::max(a.digits.size(), b.digits.size());
  for (size_t i = 0; i < count; ++i) {
    const char left = i < a.digits.size() ? a.digits[i] : '0';
    const char right = i < b.digits.size() ? b.digits[i] : '0';
    if (left == right) continue;
    return left < right ? -1 : 1;
  }
  return 0;
}

inline int64_t DecQuotientPlace(const Decimal& a, const Decimal& b) {
  return a.Adjusted() - b.Adjusted() - (DecSignificandOrder(a, b) < 0 ? 1 : 0);
}

inline Decimal DecDiv(const Decimal& a, const Decimal& b) {
  DecCheckDivisor(a, b);
  const bool negative = a.neg != b.neg;
  const int64_t preferred = a.exp - b.exp;
  if (a.IsZero()) return DecFix(Decimal(negative, "0", preferred));
  // Calculate through the guard digit, then encode a nonzero remainder as a
  // sticky digit.
  int64_t place = DecQuotientPlace(a, b) - dec_context.prec;
  DecBig quotient, remainder;
  DecScaledDivMod(a, b, place, quotient, remainder);
  std::string digits = DecToDigits(quotient);
  if (!remainder.d.empty()) {
    digits += '1';
    --place;
  } else {
    while (place < preferred && digits.back() == '0') {
      digits.pop_back();
      ++place;
    }
  }
  return DecFix(Decimal(negative, digits, place));
}

// (a // b, a % b): the quotient is truncated toward zero, the remainder has the
// sign of a.
inline void DecDivide(const Decimal& a, const Decimal& b, Decimal& quo,
                      Decimal& rem) {
  DecCheckDivisor(a, b);
  const bool sign = a.neg != b.neg;
  const int64_t unit = std::min(a.exp, b.exp);
  const int64_t leading = a.IsZero() ? -1 : DecQuotientPlace(a, b);
  if (leading >= dec_context.prec)
    DecInvalid("[<class 'decimal.DivisionImpossible'>]");
  if (leading < 0) {
    quo = Decimal(sign, "0", 0);
    rem = Decimal(a.neg, a.IsZero() ? "0" : a.digits + DecZeros(a.exp - unit),
                  unit);
    return;
  }
  DecBig quotient, remainder;
  DecScaledDivMod(a, b, 0, quotient, remainder);
  quo = Decimal(sign, DecToDigits(quotient), 0);
  rem = Decimal(a.neg, DecToDigits(remainder), unit);
}

inline Decimal DecFloorDiv(const Decimal& a, const Decimal& b) {
  Decimal q, r;
  DecDivide(a, b, q, r);
  return q;
}

inline Decimal DecMod(const Decimal& a, const Decimal& b) {
  Decimal q, r;
  DecDivide(a, b, q, r);
  return DecFix(r);
}

// Operators for the generic helpers (sum, accumulate, reduce).
inline Decimal operator+(const Decimal& a, const Decimal& b) {
  return DecAdd(a, b);
}
inline Decimal operator-(const Decimal& a, const Decimal& b) {
  return DecSub(a, b);
}
inline Decimal operator*(const Decimal& a, const Decimal& b) {
  return DecMul(a, b);
}
inline Decimal operator/(const Decimal& a, const Decimal& b) {
  return DecDiv(a, b);
}
inline Decimal operator%(const Decimal& a, const Decimal& b) {
  return DecMod(a, b);
}
inline Decimal operator-(const Decimal& a) { return DecNeg(a); }
inline Decimal& operator+=(Decimal& a, const Decimal& b) {
  return a = DecAdd(a, b);
}

// ---- Comparison

inline int DecCmp(const Decimal& a, const Decimal& b) {
  if (a.IsZero()) return b.IsZero() ? 0 : (b.neg ? 1 : -1);
  if (b.IsZero() || a.neg != b.neg) return a.neg ? -1 : 1;

  const int64_t left = a.Adjusted(), right = b.Adjusted();
  const int magnitude =
      left == right ? DecSignificandOrder(a, b) : (left < right ? -1 : 1);
  return a.neg ? -magnitude : magnitude;
}

template <typename T,
          std::enable_if_t<IsNum<T> || std::is_same_v<T, Bool8>, int> = 0>
bool UnionCrossEq(const Decimal& a, const T& b) {
  if constexpr (std::is_floating_point_v<T>) {
    return std::isfinite(b) && DecCmp(a, DecFromDouble(b)) == 0;
  } else if constexpr (std::is_same_v<T, Bool8>) {
    return DecCmp(a, Decimal(static_cast<bool>(b))) == 0;
  } else {
    return DecCmp(a, Decimal(b)) == 0;
  }
}
template <typename T,
          std::enable_if_t<IsNum<T> || std::is_same_v<T, Bool8>, int> = 0>
bool UnionCrossEq(const T& a, const Decimal& b) {
  return UnionCrossEq(b, a);
}

#ifdef COMPETITIVE_TRANSPILER_RUNTIME_FRACTION_H_
inline bool UnionCrossEq(const Decimal& a, const Fraction& b) {
  const DecBig product = DecMulBig(DecFromDigits(a.digits),
                                   DecFromU64(static_cast<uint64_t>(b.den)));
  return DecCmp(Decimal(a.neg, DecToDigits(product), a.exp), Decimal(b.num)) ==
         0;
}
inline bool UnionCrossEq(const Fraction& a, const Decimal& b) {
  return UnionCrossEq(b, a);
}
#endif

inline bool operator==(const Decimal& a, const Decimal& b) {
  return DecCmp(a, b) == 0;
}
inline bool operator!=(const Decimal& a, const Decimal& b) {
  return DecCmp(a, b) != 0;
}
inline bool operator<(const Decimal& a, const Decimal& b) {
  return DecCmp(a, b) < 0;
}
inline bool operator<=(const Decimal& a, const Decimal& b) {
  return DecCmp(a, b) <= 0;
}
inline bool operator>(const Decimal& a, const Decimal& b) {
  return DecCmp(a, b) > 0;
}
inline bool operator>=(const Decimal& a, const Decimal& b) {
  return DecCmp(a, b) >= 0;
}

// ---- Conversion to a string, a float and an int

inline std::string DecFixedDigits(std::string digits, int64_t exponent) {
  if (exponent >= 0) {
    digits.append(static_cast<size_t>(exponent), '0');
    return digits;
  }
  const int64_t split = static_cast<int64_t>(digits.size()) + exponent;
  if (split <= 0) return "0." + DecZeros(-split) + digits;
  digits.insert(static_cast<size_t>(split), 1, '.');
  return digits;
}

inline std::string ToStr(const Decimal& d) {
  const bool scientific = d.exp > 0 || d.Adjusted() < -6;
  const int64_t displayed_exp =
      scientific ? 1 - static_cast<int64_t>(d.digits.size()) : d.exp;
  std::string result = DecFixedDigits(d.digits, displayed_exp);
  if (d.neg) result.insert(0, 1, '-');
  if (scientific) {
    const int64_t exponent = d.Adjusted();
    result += exponent >= 0 ? "E+" : "E";
    result += std::to_string(exponent);
  }
  return result;
}
inline std::string Repr(const Decimal& d) {
  return "Decimal('" + ToStr(d) + "')";
}

inline double DecToFloat(const Decimal& d) {
  return std::strtod(ToStr(d).c_str(), nullptr);
}
inline Decimal::operator double() const { return DecToFloat(*this); }

// int(d): truncation toward zero.
inline int64_t DecToInt(const Decimal& d) {
  std::string s;
  if (d.exp >= 0) {
    if (d.IsZero()) return 0;
    s = d.digits + DecZeros(d.exp);
  } else {
    const int64_t keep = static_cast<int64_t>(d.digits.size()) + d.exp;
    s = keep <= 0 ? "0" : d.digits.substr(0, static_cast<size_t>(keep));
  }
  if (s.size() > 19) IntOverflow();
  const unsigned __int128 v = [&] {
    unsigned __int128 x = 0;
    for (char c : s) x = x * 10 + static_cast<unsigned>(c - '0');
    return x;
  }();
  const unsigned __int128 limit =
      static_cast<unsigned __int128>(INT64_MAX) + (d.neg ? 1 : 0);
  if (v > limit) IntOverflow();
  return d.neg ? static_cast<int64_t>(0 - static_cast<uint64_t>(v))
               : static_cast<int64_t>(v);
}

// ---- Methods

inline Decimal DecQuantize(const Decimal& a, const Decimal& e,
                           const std::string& rounding_name) {
  const int mode = rounding_name.empty() ? dec_context.rounding
                                         : DecParseRounding(rounding_name);
  const int64_t place = e.exp;
  const int64_t span = dec_context.prec - 1;
  if (place < dec_context.emin - span || place > dec_context.emax)
    DecInvalid("target exponent out of bounds in quantize");
  if (a.IsZero()) return Decimal(a.neg, "0", place);

  // At this fixed exponent the highest occupied place must fit both limits.
  const auto check_place = [&](int64_t high) {
    if (high > dec_context.emax)
      DecInvalid("exponent of quantize result too large for current context");
    if (high > place + span)
      DecInvalid("quantize result has too many digits for current context");
  };
  check_place(a.Adjusted());
  Decimal result = DecRescale(a, place, mode);
  check_place(result.Adjusted());  // A carry can occupy one more place.
  return result;
}

inline Decimal DecToIntegral(const Decimal& a,
                             const std::string& rounding_name = "") {
  if (a.exp >= 0) return a;
  const int mode = rounding_name.empty() ? dec_context.rounding
                                         : DecParseRounding(rounding_name);
  return DecRescale(a, 0, mode);
}

inline Decimal DecNormalizeValue(const Decimal& a) {
  Decimal result = DecFix(a);
  if (result.IsZero()) {
    result.exp = 0;
    return result;
  }
  const size_t zeros =
      result.digits.size() - 1 - result.digits.find_last_not_of('0');
  const int64_t shift =
      std::min(static_cast<int64_t>(zeros), dec_context.emax - result.exp);
  result.digits.resize(result.digits.size() - static_cast<size_t>(shift));
  result.exp += shift;
  return result;
}

// Return floor(sqrt(radicand)) and whether the root is exact.
// After consuming each pair, remainder = prefix - root^2. Appending
// digit d to the root consumes d * (20 * root + d) from the new remainder.
inline std::pair<std::string, bool> DecIntegerRoot(std::string_view radicand) {
  DecBig root, remainder;
  for (size_t i = 0; i < radicand.size();) {
    uint32_t pair = static_cast<uint32_t>(radicand[i++] - '0');
    if ((radicand.size() - i) % 2 != 0) {
      pair = pair * 10 + static_cast<uint32_t>(radicand[i++] - '0');
    }
    remainder = DecAddBig(DecMulSmall(remainder, 100), DecFromU64(pair));
    const DecBig slope = DecMulSmall(root, 20);
    uint32_t low = 0, high = 10;
    while (high - low > 1) {
      const uint32_t mid = (low + high) / 2;
      const DecBig cost = DecMulSmall(DecAddBig(slope, DecFromU64(mid)), mid);
      if (DecCmpBig(cost, remainder) <= 0)
        low = mid;
      else
        high = mid;
    }
    const DecBig digit = DecFromU64(low);
    remainder = DecSubBig(remainder, DecMulSmall(DecAddBig(slope, digit), low));
    root = DecAddBig(DecMulSmall(root, 10), digit);
  }
  return {DecToDigits(root), remainder.d.empty()};
}

inline Decimal DecSqrt(const Decimal& a) {
  const auto floor_half = [](int64_t n) { return n / 2 - (n % 2 < 0 ? 1 : 0); };
  const int64_t preferred = floor_half(a.exp);
  if (a.IsZero()) return DecFix(Decimal(a.neg, "0", preferred));
  if (a.neg) DecInvalid("sqrt(-x), x > 0");

  const int64_t precision = dec_context.prec;
  int64_t place = floor_half(a.Adjusted()) - precision;
  const int64_t scale = a.exp - 2 * place;
  std::string integer = a.digits;
  bool discarded = false;
  if (scale < 0) {
    const int64_t end = static_cast<int64_t>(integer.size()) + scale;
    discarded = !DecAllZeros(integer, end);
    integer.resize(static_cast<size_t>(end));
  } else {
    integer += DecZeros(scale);
  }

  auto [digits, exact] = DecIntegerRoot(integer);
  if (exact && !discarded) {
    if (place > preferred) {
      digits += DecZeros(place - preferred);
      place = preferred;
    }
    while (place < preferred && digits.back() == '0') {
      digits.pop_back();
      ++place;
    }
  } else {
    // One extra nonzero digit records a remainder beyond the guard digit.
    digits += '1';
    --place;
  }
  return DecFix(Decimal(false, digits, place), precision, kDecHalfEven);
}

// ---- format(d, spec): the f type only (fill, align, sign, 0, width,
// precision). The rounding mode is the context's.

inline Str Format(const Decimal& d, const Str& spec) {
  if (spec.empty()) return ToStr(d);
  const FormatSpec f = ParseFormatSpec(spec);
  if (f.alt || f.grouping != 0 || (f.type != 'f' && f.type != 'F')) {
    Fatal("NotImplementedError",
          "Decimal: only the f format type (without # and grouping) is "
          "supported");
  }
  Decimal x = d;
  if (f.precision >= 0) x = DecRescale(x, -f.precision, dec_context.rounding);
  if (x.IsZero() && x.exp > 0) x = DecRescale(x, 0, dec_context.rounding);
  return PadFormatted(f, SignString(f, x.neg), DecFixedDigits(x.digits, x.exp),
                      '>');
}

// ---- Hash (equal values have equal hashes: the value is normalized first)

template <>
struct Hasher<Decimal> {
  size_t operator()(const Decimal& d) const {
    if (d.IsZero()) return 0;
    std::string s = d.digits;
    int64_t exp = d.exp;
    while (s.size() > 1 && s.back() == '0') {
      s.pop_back();
      ++exp;
    }
    return std::hash<std::string>()(s) * 31 + std::hash<int64_t>()(exp) * 7 +
           (d.neg ? 1 : 0);
  }
};

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_DECIMAL_H_
