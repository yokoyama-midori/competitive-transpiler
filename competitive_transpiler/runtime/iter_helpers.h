// ---------------------------------------------------------------------------
// Iteration helpers

// Converts an iterable to a list (a snapshot for sets and dicts).
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_ITER_HELPERS_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_ITER_HELPERS_H_
#include "prelude.h"
#include "comparison.h"
#include "list.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace pyrt {

template <typename T>
List<T> Copy(const List<T>& list) {
  List<T> result;
  result.vec() = list.vec();
  return result;
}

template <typename T>
List<T> AsList(const List<T>& list) {
  return list;
}
template <typename T>
List<T> AsList(const Set<T>& set) {
  List<T> result;
  set.ForEach([&](const T& v) { result.vec().push_back(v); });
  return result;
}
template <typename K, typename V>
List<K> AsList(const Dict<K, V>& dict) {
  List<K> result;
  dict.ForEach([&](const typename Dict<K, V>::Entry& e) {
    result.vec().push_back(e.first);
  });
  return result;
}
inline List<Str> AsList(const Str& s) {
  List<Str> result;
  for (char c : s) result.vec().push_back(Str(1, c));
  return result;
}
// A tuple whose elements all have the same type can be iterated like a list.
template <typename T, typename... Ts>
List<T> AsList(const std::tuple<T, Ts...>& tuple) {
  static_assert((std::is_same_v<T, Ts> && ...),
                "only a tuple of one element type can be iterated");
  List<T> result;
  std::apply([&](const auto&... v) { (result.vec().push_back(v), ...); },
             tuple);
  return result;
}
template <typename Out, typename... Ts, typename Convert>
List<Out> TupleToList(const std::tuple<Ts...>& tuple, Convert convert) {
  List<Out> result;
  result.vec().reserve(sizeof...(Ts));
  std::apply(
      [&](const auto&... v) { (result.vec().push_back(convert(v)), ...); },
      tuple);
  return result;
}

}  // namespace pyrt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITER_HELPERS_H_
