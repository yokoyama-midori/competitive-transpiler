// ---------------------------------------------------------------------------
// copy.copy / copy.deepcopy
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_COPY_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_COPY_H_
#include "prelude.h"
#include "vtuple.h"
#ifdef COMPETITIVE_TRANSPILER_INT_PROMOTE
#include "bigint.h"
#include "int_promote.h"
#endif

namespace rt {

template <typename T>
class Deque;

template <typename T>
T ShallowCopy(const T& x) {
  return x;  // numbers, strings and tuples are immutable (a tuple's elements
             // are shared)
}
template <typename T>
List<T> ShallowCopy(const List<T>& x) {
  return Copy(x);
}
template <typename K, typename V>
Dict<K, V> ShallowCopy(const Dict<K, V>& x) {
  Dict<K, V> result(x.Mode());
  result.CopyFactoryFrom(x);
  x.ForEach([&](const typename Dict<K, V>::Entry& e) {
    result.Upsert(e.first, V()) = e.second;
  });
  return result;
}
template <typename T>
Set<T> ShallowCopy(const Set<T>& x) {
  Set<T> result;
  x.ForEach([&](const T& v) { result.Add(v); });
  return result;
}
template <typename T>
Deque<T> ShallowCopy(const Deque<T>& x) {
  Deque<T> result(x.maxlen());
  result.vec() = x.vec();
  return result;
}

template <typename T>
T DeepCopy(const T& x) {
  return x;
}
template <typename T>
List<T> DeepCopy(const List<T>& x);
template <typename K, typename V>
Dict<K, V> DeepCopy(const Dict<K, V>& x);
template <typename T>
Set<T> DeepCopy(const Set<T>& x);
template <typename T>
Deque<T> DeepCopy(const Deque<T>& x);
template <typename... Ts>
std::tuple<Ts...> DeepCopy(const std::tuple<Ts...>& x);

template <typename T>
List<T> DeepCopy(const List<T>& x) {
  List<T> result;
  result.vec().reserve(x.vec().size());
  for (const auto& item : x.vec()) result.vec().push_back(DeepCopy(T(item)));
  return result;
}
template <typename K, typename V>
Dict<K, V> DeepCopy(const Dict<K, V>& x) {
  Dict<K, V> result(x.Mode());
  result.CopyFactoryFrom(x);
  x.ForEach([&](const typename Dict<K, V>::Entry& e) {
    result.Upsert(DeepCopy(e.first), V()) = DeepCopy(e.second);
  });
  return result;
}
template <typename T>
Set<T> DeepCopy(const Set<T>& x) {
  Set<T> result;
  const auto items =
      AsList(x);  // keep the temporary list alive while iterating
  for (const auto& item : items.vec()) result.Add(DeepCopy(T(item)));
  return result;
}
template <typename T>
Deque<T> DeepCopy(const Deque<T>& x) {
  Deque<T> result(x.maxlen());
  for (const auto& item : x.vec()) result.vec().push_back(DeepCopy(T(item)));
  return result;
}
template <typename... Ts>
std::tuple<Ts...> DeepCopy(const std::tuple<Ts...>& x) {
  return std::apply(
      [](const auto&... xs) { return std::tuple<Ts...>(DeepCopy(xs)...); }, x);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_COPY_H_
