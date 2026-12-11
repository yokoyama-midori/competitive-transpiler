// ---------------------------------------------------------------------------
// divmod, round(x, n), min / max with default, sum with start
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_NUMERIC_MISC_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_NUMERIC_MISC_H_
#include "prelude.h"
#include "concat.h"
#include "dict_methods.h"
#include "builtins.h"
#include "exceptions.h"
#include "vtuple.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif
#include "int_promote_div.h"
#include "bigint_pow.h"

namespace pyrt {

inline std::tuple<int64_t, int64_t> DivMod(int64_t a, int64_t b) {
  const int64_t q = FloorDiv(a, b);
  return {q, Mod(a, b)};
}

inline std::tuple<double, double> DivMod(double a, double b) {
  const double q = FloorDiv(a, b);
  return {q, Mod(a, b)};
}

// round(x, n) for a float: the correctly rounded decimal (ties to even on the
// exact value).
inline double RoundDigits(double x, Idx n) {
  if (!std::isfinite(x)) return x;
  if (n >= 0) {
    if (n > 300) return x;
    char buffer[1024];
    std::snprintf(buffer, sizeof buffer, "%.*f", static_cast<int>(n), x);
    return std::strtod(buffer, nullptr);
  }
  const double p = std::pow(10.0, static_cast<double>(-n));
  return std::nearbyint(x / p) * p;
}

// round(x, n) for an int: only a negative n changes the value (ties to even).
inline int64_t RoundIntDigits(int64_t x, int64_t n) {
  if (n >= 0) return x;
  if (n < -18) return 0;
  int64_t p = 1;
  for (int64_t i = 0; i < -n; ++i) p *= 10;
  int64_t q = FloorDiv(x, p);
  const int64_t rem = x - q * p;
  if (2 * rem > p || (2 * rem == p && (q & 1))) ++q;
  return q * p;
}

template <typename R, typename T, typename D>
R MinDefault(const List<T>& list, const D& fallback) {
  if (list.vec().empty()) return static_cast<R>(fallback);
  return static_cast<R>(Min(list));
}

template <typename R, typename T, typename D>
R MaxDefault(const List<T>& list, const D& fallback) {
  if (list.vec().empty()) return static_cast<R>(fallback);
  return static_cast<R>(Max(list));
}

// operator.add (also used when passed as functions, and by sum(x, start)).
template <typename A, typename B>
auto OpAdd(const A& a, const B& b) -> decltype(a + b) {
  if constexpr (std::is_same_v<A, Int> && std::is_same_v<B, Int>) {
    return IAdd(a, b);
  } else {
    return a + b;
  }
}
template <typename T>
List<T> OpAdd(const List<T>& a, const List<T>& b) {
  return Add(a, b);
}
template <typename T>
VTuple<T> OpAdd(const VTuple<T>& a, const VTuple<T>& b) {
  return Add(a, b);
}
template <typename Acc, typename T, typename S>
Acc SumStart(const List<T>& list, const S& start) {
  Acc acc = start;
  for (const auto& x : list.vec()) acc = OpAdd(acc, x);
  return acc;
}

// dict.fromkeys(keys, value): every key gets the same value (list
// and similar use the same object)
template <typename D, typename L, typename V>
D DictFromKeys(const L& keys, const V& value) {
  D d;
  for (const auto& k : keys.vec()) SetItem(d, k, value);
  return d;
}

// dict(list of (key, value) pairs):
// later keys overwrite earlier values (the position stays the first)
template <typename D, typename K, typename V>
D DictFromPairs(const List<std::tuple<K, V>>& pairs) {
  D d;
  for (const auto& p : pairs.vec()) SetItem(d, std::get<0>(p), std::get<1>(p));
  return d;
}

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
inline std::tuple<Int, Int> DivMod(const Int& a, const Int& b) {
  return {FloorDiv(a, b), Mod(a, b)};
}
#endif

#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
// round(x, n) for integer x and n < 0 (round to a power of 10;
// round to a power of 10; ties go to even)
inline Int RoundIntDigits(const Int& x, const Int& n) {
  if (n.sign() >= 0) return x;
  Int p = Int::pow(Int(10), -n);
  Int q, r;
  Int::floordivmod(x, p, q, r);
  Int twice = r * Int(2);
  int c = compare(twice, p);
  if (c > 0 || (c == 0 && (q % Int(2)) != Int(0))) q = q + Int(1);
  return q * p;
}
#endif

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_NUMERIC_MISC_H_
