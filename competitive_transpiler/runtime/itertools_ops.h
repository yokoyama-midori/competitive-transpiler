// operator functions and sum helper
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_OPS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_OPS_H_
#include "prelude.h"
#include "numeric_misc.h"
#include "concat.h"
#include "set_methods.h"
#include "range.h"
#include "vtuple.h"
#include "dict.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

// operator.sub and friends (also used when passed as functions).
template <typename A, typename B>
auto OpSub(const A& a, const B& b) -> decltype(a - b) {
  if constexpr (std::is_same_v<A, Int> && std::is_same_v<B, Int>) {
    return ISub(a, b);
  } else {
    return a - b;
  }
}
template <typename A, typename B>
auto OpMul(const A& a, const B& b) -> decltype(a * b) {
  if constexpr (std::is_same_v<A, Int> && std::is_same_v<B, Int>) {
    return IMul(a, b);
  } else {
    return a * b;
  }
}
template <typename T>
List<T> OpMul(const List<T>& a, Idx n) {
  return Mul(a, n);
}
inline Str OpMul(const Str& a, Idx n) { return Mul(a, n); }
template <typename A, typename B>
double OpTrueDiv(const A& a, const B& b) {
  if constexpr (IsInt<A> && IsInt<B>) {
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
    return TrueDiv(static_cast<Int>(a), static_cast<Int>(b));
#else
    return Div(static_cast<double>(a), static_cast<double>(b));
#endif
  } else {
    return FloatDiv(static_cast<double>(a), static_cast<double>(b));
  }
}
template <typename A, typename B>
auto OpFloorDiv(const A& a, const B& b) {
  if constexpr (IsInt<A> && IsInt<B>) {
    return FloorDiv(static_cast<Int>(a), static_cast<Int>(b));
  } else {
    return FloorDiv(static_cast<double>(a), static_cast<double>(b));
  }
}
// operator.and_, or_, xor, lshift, rshift (when passed as functions). bool with
// bool gives bool; integers give int64_t; sets give set operations.
template <typename A, typename B>
auto OpAnd(const A& a, const B& b) {
  if constexpr (std::is_same_v<A, bool> && std::is_same_v<B, bool>)
    return static_cast<bool>(a && b);
  else
    return static_cast<Int>(a) & static_cast<Int>(b);
}
template <typename T>
Set<T> OpAnd(const Set<T>& a, const Set<T>& b) {
  return Intersection(a, b);
}
template <typename A, typename B>
auto OpOr(const A& a, const B& b) {
  if constexpr (std::is_same_v<A, bool> && std::is_same_v<B, bool>)
    return static_cast<bool>(a || b);
  else
    return static_cast<Int>(a) | static_cast<Int>(b);
}
template <typename T>
Set<T> OpOr(const Set<T>& a, const Set<T>& b) {
  return Union(a, b);
}
template <typename A, typename B>
auto OpXor(const A& a, const B& b) {
  if constexpr (std::is_same_v<A, bool> && std::is_same_v<B, bool>)
    return static_cast<bool>(a != b);
  else
    return static_cast<Int>(a) ^ static_cast<Int>(b);
}
template <typename T>
Set<T> OpXor(const Set<T>& a, const Set<T>& b) {
  return SymmetricDifference(a, b);
}
template <typename A, typename B>
Int OpLShift(const A& a, const B& b) {
  return IShl(static_cast<Int>(a), static_cast<Int>(b));
}
template <typename A, typename B>
Int OpRShift(const A& a, const B& b) {
  return IShr(static_cast<Int>(a), static_cast<Int>(b));
}

template <typename A, typename B>
auto OpMod(const A& a, const B& b) {
  if constexpr (IsInt<A> && IsInt<B>) {
    return Mod(static_cast<Int>(a), static_cast<Int>(b));
  } else {
    return Mod(static_cast<double>(a), static_cast<double>(b));
  }
}

// sum(x) for a generic iterable (used when sum is passed as a function).
template <typename T>
auto SumOf(const List<T>& list) {
  using R = std::conditional_t<std::is_floating_point_v<T>, double, Int>;
  R total = 0;
  for (const auto& x : list.vec()) {
    if constexpr (std::is_same_v<R, Int>) {
      total = IAdd(total, static_cast<Int>(x));
    } else {
      total += static_cast<R>(x);
    }
  }
  return total;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITERTOOLS_OPS_H_
