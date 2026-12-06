// --int-overflow=promote のときの、Int（多倍長整数）を受ける、Python の int
// の演算。 check と wrap では、Int が int64_t の別名なので、この chunk
// は使わない（int64_t の版が、03_int_arith と 04_numbers にある）。
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_00C_INT_PROMOTE_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_00C_INT_PROMOTE_H_
#include "00_prelude.h"
#include "00b_bigint.h"

namespace pyrt {

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
namespace big {  // 演算子は、ADL（引数の名前空間の探索）で見つかるように、Int
                 // と同じ名前空間に置く
inline Int& operator+=(Int& a, const Int& b) {
  a = a + b;
  return a;
}
inline Int& operator-=(Int& a, const Int& b) {
  a = a - b;
  return a;
}
inline Int& operator*=(Int& a, const Int& b) {
  a = a * b;
  return a;
}
inline Int& operator<<=(Int& a, const Int& b) {
  a = a << b;
  return a;
}
inline Int& operator>>=(Int& a, const Int& b) {
  a = a >> b;
  return a;
}
inline Int& operator&=(Int& a, const Int& b) {
  a = a & b;
  return a;
}
inline Int& operator|=(Int& a, const Int& b) {
  a = a | b;
  return a;
}
inline Int& operator^=(Int& a, const Int& b) {
  a = a ^ b;
  return a;
}
// Int と double の比較（Python と同じく、厳密。-1, 0, 1。nan は 2）
inline int compare_double(const Int& a, double d) {
  if (std::isnan(d)) return 2;
  if (std::isinf(d)) return d > 0 ? -1 : 1;
  double t = std::trunc(d);
  int c = compare(a, Int::from_double(t));
  if (c != 0) return c;
  double frac = d - t;
  return frac > 0 ? -1 : (frac < 0 ? 1 : 0);
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator<(const Int& a, D d) {
  int c = compare_double(a, d);
  return c == -1;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator<=(const Int& a, D d) {
  int c = compare_double(a, d);
  return c == -1 || c == 0;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator>(const Int& a, D d) {
  int c = compare_double(a, d);
  return c == 1;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator>=(const Int& a, D d) {
  int c = compare_double(a, d);
  return c == 1 || c == 0;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator==(const Int& a, D d) {
  return compare_double(a, d) == 0;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator!=(const Int& a, D d) {
  return compare_double(a, d) != 0;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator<(D d, const Int& a) {
  return a > d;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator<=(D d, const Int& a) {
  return a >= d;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator>(D d, const Int& a) {
  return a < d;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator>=(D d, const Int& a) {
  return a <= d;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator==(D d, const Int& a) {
  return a == d;
}
template <typename D, typename = std::enable_if_t<std::is_floating_point_v<D>>>
bool operator!=(D d, const Int& a) {
  return a != d;
}
inline Int operator+(const Int& a) { return a; }
inline Int& operator++(Int& a) {
  a = a + Int(1);
  return a;
}
inline Int& operator--(Int& a) {
  a = a - Int(1);
  return a;
}
}  // namespace big

// 添字と個数に使う int64_t への変換（範囲を超える値は、OverflowError。Python
// では、IndexError か、スライスの端の丸め）
__attribute__((always_inline)) inline int64_t IdxOf(const Int& x) {
  if (!x.fits_i64())
    Fatal("OverflowError", "cannot fit 'int' into an index-sized integer");
  return x.to_i64();
}
// 添字、個数、位置を表す、ランタイムの関数の引数。int64_t と Int
// の、どちらからも作れる（範囲を超える Int は、OverflowError）
struct Idx {
  int64_t v;
  __attribute__((always_inline)) Idx(int64_t x)
      : v(x) {}         // NOLINT: 暗黙の変換を許す
  Idx(int x) : v(x) {}  // NOLINT
  __attribute__((always_inline)) Idx(const Int& x) : v(IdxOf(x)) {}  // NOLINT
  operator int64_t() const { return v; }                             // NOLINT
  Idx& operator++() {
    ++v;
    return *this;
  }
  Idx& operator--() {
    --v;
    return *this;
  }
  Idx& operator+=(int64_t x) {
    v += x;
    return *this;
  }
  Idx& operator-=(int64_t x) {
    v -= x;
    return *this;
  }
};

__attribute__((always_inline)) inline Int IAdd(const Int& a, const Int& b) {
  return a + b;
}
__attribute__((always_inline)) inline Int ISub(const Int& a, const Int& b) {
  return a - b;
}
__attribute__((always_inline)) inline Int IMul(const Int& a, const Int& b) {
  return a * b;
}
__attribute__((always_inline)) inline Int INeg(const Int& a) { return -a; }
inline Int IShl(const Int& a, const Int& n) {
  if (n.sign() < 0) Fatal("ValueError", "negative shift count");
  if (!n.is_small() || n.to_i64() > (int64_t(1) << 40))
    Fatal("OverflowError", "too many digits in integer");
  return a << n;
}
inline Int IShr(const Int& a, const Int& n) {
  if (n.sign() < 0) Fatal("ValueError", "negative shift count");
  return a >> n;
}
__attribute__((always_inline)) inline Int FloorDiv(const Int& a, const Int& b) {
  if (b.is_zero())
    Fatal("ZeroDivisionError", "integer division or modulo by zero");
  return a / b;
}
__attribute__((always_inline)) inline Int Mod(const Int& a, const Int& b) {
  if (b.is_zero()) Fatal("ZeroDivisionError", "integer modulo by zero");
  return a % b;
}
// The slow path (big operands, big or zero modulus) stays out of line so the
// small-operand path inlines into the caller's loop.
[[gnu::noinline]] Int MulModSlow(const Int& a, const Int& b,
                                 const Int& modulus) {
  if (modulus.is_zero()) Fatal("ZeroDivisionError", "integer modulo by zero");
  return (a * b) % modulus;
}

template <bool ProductFits = false>
__attribute__((always_inline)) inline Int MulMod(const Int& a, const Int& b,
                                                 const Int& modulus) {
  if (__builtin_expect(!modulus.is_zero() && a.fits_i64() && b.fits_i64() &&
                           modulus.fits_i64(),
                       1)) {
    const int64_t x = a.to_i64();
    const int64_t y = b.to_i64();
    const int64_t m = modulus.to_i64();
    if (m == -1) return 0;
    int64_t product;
    int64_t remainder;
    if constexpr (ProductFits) {
      remainder = (x * y) % m;
    } else if (!__builtin_mul_overflow(x, y, &product)) {
      remainder = product % m;
    } else {
      remainder = static_cast<int64_t>((static_cast<__int128>(x) * y) % m);
    }
    if (remainder != 0 && ((remainder < 0) != (m < 0))) remainder += m;
    return remainder;
  }
  return MulModSlow(a, b, modulus);
}

// (a * b) % Modulus with a positive compile-time modulus: the constant divisor
// lets the compiler replace the division with a multiply and a shift.
template <int64_t Modulus>
__attribute__((always_inline)) inline Int MulModConst(const Int& a,
                                                      const Int& b) {
  static_assert(Modulus > 0, "the modulus must be positive");
  if (__builtin_expect(a.fits_i64() && b.fits_i64(), 1)) {
    const int64_t x = a.to_i64();
    const int64_t y = b.to_i64();
    int64_t product;
    if (!__builtin_mul_overflow(x, y, &product)) {
      int64_t remainder = product % Modulus;
      if (remainder < 0) remainder += Modulus;
      return Int(remainder);
    }
  }
  return MulModSlow(a, b, Int(Modulus));
}

inline Int IntPow(const Int& base, const Int& exp) {
  if (exp.sign() < 0)
    Fatal("ValueError",
          "negative exponent is not supported (the result would be float)");
  if (!exp.is_small()) {
    if (base.is_small() && (base.to_i64() == 0 || base.to_i64() == 1))
      return base;
    Fatal("OverflowError", "exponent too large");
  }
  return Int::pow(base, exp);
}
inline Int Abs(const Int& x) { return abs(x); }
// a / b（整数どうしの真の除算）。Python と同じく、正しく丸めた double（double
// にしてから割ると、2^53 を超える値で、最後の桁が違う）
inline double TrueDiv(const Int& a, const Int& b) {
  if (b.is_zero()) Fatal("ZeroDivisionError", "division by zero");
  if (a.is_small() && b.is_small()) {
    const int64_t x = a.to_i64(), y = b.to_i64();
    const int64_t lim = int64_t(1) << 53;
    if (x > -lim && x < lim && y > -lim && y < lim)
      return static_cast<double>(x) / static_cast<double>(y);
  }
  if (a.is_zero()) return b.sign() < 0 ? -0.0 : 0.0;
  const bool neg = (a.sign() < 0) != (b.sign() < 0);
  Int x = abs(a), y = abs(b);
  const int64_t shift =
      56 + static_cast<int64_t>(y.bit_length()) -
      static_cast<int64_t>(x.bit_length());  // 商が 56 ビット以上
  if (shift > 0)
    x = x << Int(shift);
  else if (shift < 0)
    y = y << Int(-shift);
  Int q, r;
  Int::floordivmod(x, y, q, r);
  const Int qq =
      (q << Int(1)) +
      Int(r.is_zero()
              ? 0
              : 1);  // 余りがあることを、最下位のビットに残す（丸めの向きを、正しくするため）
  const double d = qq.to_double();  // 56 ビット以上の整数を、最も近い double へ
  const int e = static_cast<int>(
      std::max<int64_t>(-100000, std::min<int64_t>(100000, -(shift + 1))));
  const double res = std::ldexp(d, e);
  if (std::isinf(res))
    Fatal("OverflowError", "integer division result too large for a float");
  return neg ? -res : res;
}
// 定数 k（0 でない int64_t）での // と %。k が定数として見えるように、inline
// にする（コンパイラが、除算を乗算にする）。a が小さい整数のときだけ、速い経路
__attribute__((always_inline)) inline Int FloorDivK(const Int& a, int64_t k) {
  if (a.is_small()) {
    const int64_t x = a.to_i64();
    int64_t q = x / k;
    if ((x % k != 0) && ((x < 0) != (k < 0))) --q;
    return Int(q);
  }
  return FloorDiv(a, Int(k));
}
__attribute__((always_inline)) inline Int ModK(const Int& a, int64_t k) {
  if (a.is_small()) {
    const int64_t x = a.to_i64();
    int64_t r = x % k;
    if (r != 0 && ((r < 0) != (k < 0))) r += k;
    return Int(r);
  }
  return Mod(a, Int(k));
}
// (x >> k) & 1（コード生成が、この形を見つけたとき。割り当てをしない）
inline Int BitAt(const Int& x, const Int& k) { return x.bit_at(k); }
inline std::string ToStr(const Int& x) { return x.to_string(); }
inline std::string Repr(const Int& x) { return x.to_string(); }
inline bool Truth(const Int& x) { return !x.is_zero(); }
// スライスの端: 範囲を超える値は、端に丸める
inline std::optional<int64_t> BoundOf(const std::optional<Int>& x) {
  if (!x) return std::nullopt;
  if (x->fits_i64()) return x->to_i64();
  return x->sign() < 0 ? INT64_MIN / 4 : INT64_MAX / 4;
}

// range
inline Int RangeNext(const Int& i, const Int&, const Int& step) {
  return i + step;
}
inline bool RangeContinues(const Int& i, const Int& stop, const Int& step) {
  return step.sign() > 0 ? i < stop : i > stop;
}
inline void CheckRangeStep(const Int& step) {
  if (step.is_zero()) Fatal("ValueError", "range() arg 3 must not be zero");
}
#endif  // COMPETITIVE_TRANSPILER_INT_PROMOTE

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_00C_INT_PROMOTE_H_
