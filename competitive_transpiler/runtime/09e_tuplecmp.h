// Lexicographic comparison of tuples.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_09E_TUPLECMP_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_09E_TUPLECMP_H_
#include "09a_comparison.h"

namespace pyrt {

// Lexicographic comparison of tuples of different lengths (std::tuple only
// compares tuples of the same length). Returns -1, 0, or 1.
template <size_t I = 0, typename... A, typename... B>
int TupleCmp(const std::tuple<A...>& a, const std::tuple<B...>& b) {
  if constexpr (I == sizeof...(A) || I == sizeof...(B)) {
    if (I == sizeof...(A)) return I == sizeof...(B) ? 0 : -1;
    return 1;
  } else {
    if (std::get<I>(a) < std::get<I>(b)) return -1;
    if (std::get<I>(b) < std::get<I>(a)) return 1;
    return TupleCmp<I + 1>(a, b);
  }
}

template <typename T, typename U>
bool TupleElemEq(const T& a, const U& b) {
  if constexpr (std::is_same_v<T, U> ||
                (std::is_arithmetic_v<T> && std::is_arithmetic_v<U>)) {
    return a == b;
  } else {
    return false;
  }
}

template <typename... Ts, typename U>
int64_t TupleCount(const std::tuple<Ts...>& tuple, const U& x) {
  int64_t count = 0;
  std::apply(
      [&](const auto&... v) { ((count += TupleElemEq(v, x) ? 1 : 0), ...); },
      tuple);
  return count;
}

template <typename Tuple, typename U, size_t... I>
int64_t TupleIndexImpl(const Tuple& tuple, const U& x,
                       std::index_sequence<I...>) {
  int64_t result = -1;
  auto check = [&](auto index) {
    if (result < 0 && TupleElemEq(std::get<decltype(index)::value>(tuple), x)) {
      result = static_cast<int64_t>(decltype(index)::value);
    }
  };
  (check(std::integral_constant<size_t, I>{}), ...);
  return result;
}

template <typename... Ts, typename U>
int64_t TupleIndex(const std::tuple<Ts...>& tuple, const U& x) {
  int64_t result = TupleIndexImpl(tuple, x, std::index_sequence_for<Ts...>{});
  if (result < 0) Fatal("ValueError", "tuple.index(x): x not in tuple");
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_09E_TUPLECMP_H_
