// ---------------------------------------------------------------------------
// Built-in functions

// Next value of a range loop. i + step
// would overflow, use the loop-ending value (stop).
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_BUILTINS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_BUILTINS_H_
#include "prelude.h"
#include "truth.h"
#include "iter_helpers.h"
#include "aggregate.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

template <typename T, typename F>
auto Map(const List<T>& list, F f) {
  using R = std::decay_t<decltype(f(std::declval<T>()))>;
  List<R> result;
  result.vec().reserve(list.vec().size());
  for (const auto& v : list.vec()) result.vec().push_back(f(v));
  return result;
}

template <typename T>
List<T> ListOf(const List<T>& list) {
  return Copy(list);
}

// list(x) when the type of x is not known where the call is written (list
// passed as a function to map, ...).
template <typename T>
List<T> ListCall(const List<T>& list) {
  return Copy(list);
}
template <typename X>
auto ListCall(const X& x) {
  return AsList(x);
}

// zip(a, b, ...) as a list of tuples (used outside the head of a for loop).
template <typename... Ts>
List<std::tuple<Ts...>> ZipList(const List<Ts>&... lists) {
  const int64_t n = std::min({lists.size()...});
  List<std::tuple<Ts...>> result;
  result.vec().reserve(static_cast<size_t>(n));
  for (size_t i = 0; i < static_cast<size_t>(n); ++i) {
    result.vec().push_back(std::tuple<Ts...>(lists.vec()[i]...));
  }
  return result;
}

// enumerate(list, start) as a list of (index, element) tuples.
template <typename T>
List<std::tuple<Int, T>> EnumerateList(const List<T>& list, Idx start) {
  List<std::tuple<Int, T>> result;
  result.vec().reserve(list.vec().size());
  int64_t i = start;
  for (const auto& v : list.vec()) {
    result.vec().push_back(std::tuple<Int, T>(Int(i++), v));
  }
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_BUILTINS_H_
