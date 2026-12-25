// Container membership.
#ifndef COMPETITIVE_TRANSPILER_RUNTIME_MEMBERSHIP_H_
#define COMPETITIVE_TRANSPILER_RUNTIME_MEMBERSHIP_H_
#include "comparison.h"

namespace rt {

// `x in container`
template <typename T, typename U>
bool In(const U& x, const List<T>& list) {
  for (const auto& v : list.vec()) {
    if (v == x) return true;
  }
  return false;
}
inline bool In(const Str& x, const Str& s) {
  return s.find(x) != std::string::npos;
}
template <typename K, typename V>
bool In(const typename Identity<K>::Type& key, const Dict<K, V>& dict) {
  return dict.Find(key) != nullptr;
}
template <typename T>
bool In(const typename Identity<T>::Type& value, const Set<T>& set) {
  return set.Contains(value);
}
template <typename K, typename V, typename = std::enable_if_t<IsInt<K>>>
bool In(double key, const Dict<K, V>& dict) {
  K converted;
  return IntegralFloatKey(key, converted) && dict.Find(converted) != nullptr;
}
template <typename T, typename = std::enable_if_t<IsInt<T>>>
bool In(double value, const Set<T>& set) {
  T converted;
  return IntegralFloatKey(value, converted) && set.Contains(converted);
}
// `x in (a, b, c)`: the elements of a tuple used this way have the same type.
template <typename U, typename... Ts>
bool In(const U& x, const std::tuple<Ts...>& tuple) {
  return std::apply([&](const auto&... v) { return ((v == x) || ...); }, tuple);
}

}  // namespace rt

#endif  // COMPETITIVE_TRANSPILER_RUNTIME_MEMBERSHIP_H_
