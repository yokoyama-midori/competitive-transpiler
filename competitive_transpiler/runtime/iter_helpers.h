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

namespace rt {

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
// Conversion of one element to T (union.h specializes this for a union target).
template <typename T>
struct ElementCaster {
  template <typename X>
  static T Cast(const X& x) {
    return static_cast<T>(x);
  }
};

// An iterable converted to a list with elements of type T (which may be a
// union type; union.h adds the overload for a Union value).
template <typename T, typename X>
List<T> AsListTyped(const X& x) {
  auto items = AsList(x);
  if constexpr (std::is_same_v<decltype(items), List<T>>) {
    return items;
  } else {
    List<T> result;
    result.vec().reserve(items.vec().size());
    for (const auto& item : items.vec())
      result.vec().push_back(ElementCaster<T>::Cast(item));
    return result;
  }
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

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_ITER_HELPERS_H_
